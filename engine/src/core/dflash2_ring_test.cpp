// src/core/dflash2_ring_test.cpp - the drafter's ring log and rebuild (Dflash2Drafter::begin_request), against the ring an uninterrupted update sequence left.
//
//     dflash2_ring_test PACK [device]
//
// Run it with STRATA_DF2_CTX_BATCH=0: scenarios 1 to 3 compare the bits, and the batched kernels for the rows of a prompt write other last bits than the rebuild
// (EXP-0030).  Scenario 6 holds with and without it.
//
// Context rows are fed with deterministic pseudo-random taps (a function of the position, so any lineage can be refed), for lineage A up to a point P, the ring is
// copied out, then the update goes on far enough to wrap the ring (and, in the other scenarios, another lineage takes over).  begin_request must then rebuild the
// window the first draft reads, [n - 2047, resume), and the K/V bytes of every rebuilt slot must equal, bit for bit, those of the copy taken at P:
//   1 rewind     : A fed to P + 600, rewound to P (a repeated or rewound prefix)             -> rebuild from the live log
//   2 parked     : A fed to P, B fed (different tokens and taps), A resumed at P             -> swap from the stash, rebuild
//   3 branch     : A fed to P + 700, a request branches at P - 300 with other tokens, then A's old branch resumes at P -> stash copy (shared chunks, copy on write)
//   4 off        : STRATA_DF2_RING_LOG=0 (env set before the run): the same rewind finds the window blank (the old behaviour), reported not asserted
//   5 evicted    : a stash too small to keep A: the resume is cold (missing rows reported, *cold set)
//   6 wide       : a round of 9 ... 16 context rows (a copy window longer than the block, allow_wide) gives the drafts, the final rows, the ring and the
//                  ring log of the same rows in two steps (context() for all but the last of them, then a plain round), bit for bit; the head is random
// Exit 0 when every assertion holds.
#include "strata/core/dflash2.hpp"

#include <cuda_runtime.h>

#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#if defined(_WIN32)
namespace {
void setenv(const char* k, const char* v, int) { _putenv_s(k, v); }
void unsetenv(const char* k) { _putenv_s(k, ""); }
}  // namespace
#endif

using strata::core::Dflash2Drafter;

namespace {
int g_fail = 0;
void check(bool ok, const char* what) {
    std::printf("  %-100s %s\n", what, ok ? "ok" : "FAIL");
    if (!ok) ++g_fail;
}

// Tap width and KV geometry come from the loaded pack (n_taps * n_embd, n_layers, n_kv_heads).

float tap_value(uint32_t lineage, int64_t pos, int i) {
    uint32_t x = (uint32_t) pos * 2654435761u ^ (uint32_t) i * 40503u ^ lineage * 97531u;
    x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; x *= 3266489917u; x ^= x >> 16;
    return ((float) (x & 0xFFFF) / 32768.0f - 1.0f) * (1.0f + 0.25f * (float) (i % 7));
}

// feeds the rows [from, to) of `lineage` (tokens: token_of(lineage, pos)) as context updates, 256 rows a call, and notes the tokens
int32_t token_of(uint32_t lineage, int64_t pos) { return (int32_t) (1000 + ((uint32_t) pos * 7919u + lineage * 104729u) % 50000u); }

bool feed(Dflash2Drafter& d, float* dev, uint32_t lineage, int64_t from, int64_t to, std::string& err) {
    const int tap_w = d.n_taps() * d.n_embd();
    std::vector<float> h((size_t) 256 * (size_t) tap_w);
    for (int64_t p0 = from; p0 < to; p0 += 256) {
        const int64_t n = std::min<int64_t>(256, to - p0);
        for (int64_t r = 0; r < n; ++r)
            for (int i = 0; i < tap_w; ++i) h[(size_t) r * (size_t) tap_w + (size_t) i] = tap_value(lineage, p0 + r, i);
        if (cudaMemcpy(dev, h.data(), (size_t) n * (size_t) tap_w * 4, cudaMemcpyHostToDevice) != cudaSuccess) { err = "upload"; return false; }
        cudaDeviceSynchronize();   // a copy from pageable memory returns before its last part is on the card, and the drafter reads on a stream of its own
        if (!d.context(dev, n, p0, err)) return false;
        std::vector<int32_t> tk((size_t) n);
        for (int64_t r = 0; r < n; ++r) tk[(size_t) r] = token_of(lineage, p0 + r);
        d.note_rows(tk.data(), n, p0);
    }
    return true;
}

std::vector<int32_t> ids_of(uint32_t lineage, int64_t n) {
    std::vector<int32_t> v((size_t) n);
    for (int64_t p = 0; p < n; ++p) v[(size_t) p] = token_of(lineage, p);
    return v;
}

// bytes of slot s of layer l: K and V, n_kv_heads x 128 floats
bool slot_equal(const Dflash2Drafter& d, const std::vector<float>& a, const std::vector<float>& b, int slot) {
    const int nkv = d.n_kv_heads(), nl = d.n_layers();
    const size_t per = (size_t) Dflash2Drafter::kRing * (size_t) nkv * 128;
    for (int l = 0; l < nl; ++l)
        for (int kv = 0; kv < 2; ++kv)
            for (int h = 0; h < nkv; ++h) {
                const size_t off = ((size_t) l * 2 + (size_t) kv) * per + ((size_t) h * Dflash2Drafter::kRing + (size_t) slot) * 128;
                if (std::memcmp(&a[off], &b[off], 128 * 4) != 0) return false;
            }
    return true;
}

// every slot of the positions [lo, hi) holds the row `ref` has (same bytes), tagged with the drafter's current epoch and that position
int count_bad(Dflash2Drafter& d, const std::vector<float>& ref, int64_t lo, int64_t hi, int* wrong_tag) {
    std::vector<float> now;
    std::vector<int64_t> tags;
    std::string err;
    if (!d.debug_ring(now, tags, err)) { std::printf("debug_ring: %s\n", err.c_str()); return 1 << 20; }
    int bad = 0;
    *wrong_tag = 0;
    for (int64_t p = lo; p < hi; ++p) {
        const int slot = (int) (p % Dflash2Drafter::kRing);
        if ((tags[(size_t) slot] & 0xFFFFFFFFll) != p || tags[(size_t) slot] < 0) { ++*wrong_tag; ++bad; continue; }
        if (!slot_equal(d, now, ref, slot)) ++bad;
    }
    return bad;
}
}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) { std::printf("usage: dflash2_ring_test PACK [device]\n"); return 2; }
    const int device = argc > 2 ? std::atoi(argv[2]) : 0;
    const bool log_off_run = std::getenv("STRATA_DF2_RING_LOG") != nullptr && std::getenv("STRATA_DF2_RING_LOG")[0] == '0';
    cudaSetDevice(device);
    std::string err;
    const int64_t P = 4227, N = 4232;   // the resumed prefix and the prompt (the agent prompt's numbers)
    float* dev = nullptr;
    std::printf("dflash2_ring_test%s\n", log_off_run ? " (STRATA_DF2_RING_LOG=0)" : "");

    auto fresh = [&](Dflash2Drafter& d) -> bool {
        if (!d.load(argv[1], device, err)) { std::printf("load: %s\n", err.c_str()); return false; }
        if (dev == nullptr && cudaMalloc((void**) &dev, (size_t) 256 * (size_t) d.n_taps() * (size_t) d.n_embd() * 4) != cudaSuccess) {
            std::printf("cudaMalloc dev failed\n"); return false;
        }
        return true;
    };
    std::vector<float> ref;
    std::vector<int64_t> reftags;
    {   // ---- 1 rewind
        std::printf("1 rewind (fed to %lld + 600, rewound to %lld, prompt %lld)\n", (long long) P, (long long) P, (long long) N);
        Dflash2Drafter d;
        if (!fresh(d)) return 2;
        if (!feed(d, dev, 1, 0, P, err)) { std::printf("feed: %s\n", err.c_str()); return 2; }
        if (!d.debug_ring(ref, reftags, err)) return 2;
        if (!feed(d, dev, 1, P, P + 600, err)) return 2;
        const std::vector<int32_t> ids = ids_of(1, N);
        bool cold = false;
        d.begin_request(ids.data(), N, P, &cold);
        int wt = 0;
        const int bad = count_bad(d, ref, N - 2047, P, &wt);
        std::printf("    rebuilt %lld rows in %.1f ms, missing %lld, slots wrong %d (wrong tag %d), cold %d\n", (long long) d.last_rebuilt, d.last_ms, (long long) d.last_missing, bad, wt, (int) cold);
        if (log_off_run) {
            check(d.last_rebuilt == 0, "log off: nothing is rebuilt (the pre-log behaviour)");
            check(bad > 0, "log off: the overwritten part of the window is blank (the defect this fixes)");
        } else {
            check(bad == 0, "every slot of [n - 2047, resume) holds its row, bitwise the original update's");
            check(d.last_rebuilt == (P + 600 - Dflash2Drafter::kRing) - (N - 2047), "only the overwritten slots were rebuilt (the others were already right)");
            check(!cold, "not cold");
        }
        // the ring must go on working: feed the prompt's remaining rows and a decode row, no stray tags
        if (!feed(d, dev, 1, P, N, err)) return 2;
    }
    if (log_off_run) {
        std::printf(g_fail == 0 ? "dflash2_ring_test: ok\n" : "dflash2_ring_test: FAILED\n");
        return g_fail == 0 ? 0 : 1;
    }
    {   // ---- 2 parked
        std::printf("2 parked (A to %lld, B to 3000, A resumed at %lld)\n", (long long) P, (long long) P);
        Dflash2Drafter d;
        if (!fresh(d)) return 2;
        if (!feed(d, dev, 1, 0, P, err)) return 2;
        {   // B takes over properly: a request for B from scratch
            const std::vector<int32_t> idsB = ids_of(2, 3000);
            bool cold = false;
            d.begin_request(idsB.data(), 3000, 0, &cold);
            if (!feed(d, dev, 2, 0, 3000, err)) return 2;
        }
        const std::vector<int32_t> ids = ids_of(1, N);
        bool cold = true;
        d.begin_request(ids.data(), N, P, &cold);
        int wt = 0;
        const int bad = count_bad(d, ref, N - 2047, P, &wt);
        std::printf("    stash hits %lld, rebuilt %lld rows in %.1f ms (swap %d), slots wrong %d (wrong tag %d), stash %.1f MiB\n", (long long) d.ring_stats.stash_hits,
                    (long long) d.last_rebuilt, d.last_ms, (int) d.last_swapped, bad, wt, (double) d.ring_stash_bytes() / 1048576.0);
        check(d.ring_stats.stash_hits == 1 && d.last_swapped, "the parked lineage came back from the stash");
        check(bad == 0, "every slot of [n - 2047, resume) holds its row, bitwise the original update's");
        check(d.last_rebuilt == P - (N - 2047), "the whole window below resume was rebuilt (a new epoch)");
        check(!cold, "not cold");
    }
    {   // ---- 3 branch
        std::printf("3 branch (A to %lld, a request at %lld with other tokens, the old branch resumed at %lld)\n", (long long) (P + 700), (long long) (P - 300), (long long) P);
        Dflash2Drafter d;
        if (!fresh(d)) return 2;
        if (!feed(d, dev, 1, 0, P + 700, err)) return 2;
        // reference at P: the ring of an uninterrupted feed to P is `ref` (same lineage, same taps)
        {   // a request that shares A up to P - 300 and then goes its own way (lineage 3 after that point)
            std::vector<int32_t> ids = ids_of(1, P - 300);
            for (int64_t p = P - 300; p < P - 300 + 400; ++p) ids.push_back(token_of(3, p));
            bool cold = false;
            d.begin_request(ids.data(), (int64_t) ids.size(), P - 300, &cold);
            if (!feed(d, dev, 3, P - 300, P - 300 + 400, err)) return 2;   // (rows after the branch point: lineage 3's taps)
        }
        const std::vector<int32_t> ids = ids_of(1, N);
        bool cold = true;
        d.begin_request(ids.data(), N, P, &cold);
        int wt = 0;
        const int bad = count_bad(d, ref, N - 2047, P, &wt);
        std::printf("    stash hits %lld, rebuilt %lld rows, missing %lld, slots wrong %d (wrong tag %d)\n", (long long) d.ring_stats.stash_hits, (long long) d.last_rebuilt,
                    (long long) d.last_missing, bad, wt);
        check(d.ring_stats.stash_hits >= 1, "the old branch was kept (copy on write) and came back");
        check(bad == 0, "the old branch's rows are bitwise the original update's, not the new branch's");
        check(!cold, "not cold");
    }
    {   // ---- 5 evicted
        std::printf("5 evicted (stash budget 0)\n");
        setenv("STRATA_DF2_LOG_MIB", "0", 1);
        Dflash2Drafter d;
        if (!fresh(d)) return 2;
        unsetenv("STRATA_DF2_LOG_MIB");
        if (!feed(d, dev, 1, 0, P, err)) return 2;
        const std::vector<int32_t> idsB = ids_of(2, 3000);
        bool cold = false;
        d.begin_request(idsB.data(), 3000, 0, &cold);
        if (!feed(d, dev, 2, 0, 3000, err)) return 2;
        const std::vector<int32_t> ids = ids_of(1, N);
        cold = false;
        d.begin_request(ids.data(), N, P, &cold);
        std::printf("    stash hits %lld, rebuilt %lld, missing %lld, cold %d\n", (long long) d.ring_stats.stash_hits, (long long) d.last_rebuilt, (long long) d.last_missing, (int) cold);
        check(cold && d.last_missing > 0 && d.last_rebuilt == 0, "no log of the lineage: cold, the missing rows are reported");
    }
    {   // ---- 6 wide
        std::printf("6 wide (rounds of 9 to 16 context rows after %lld)\n", (long long) P);
        struct Round { std::vector<int32_t> tok; std::vector<float> prob, rows, ring; std::vector<int64_t> tags; double ms = 0; };
        std::vector<Round> want, got, after_want, after_got;
        int rebuilt_bad = 0, plain_refused = 0;
        uint64_t vram[2] = {0, 0};
        for (int wide = 0; wide < 2; ++wide) {
            Dflash2Drafter d;
            if (!fresh(d)) return 2;
            const int H = d.n_embd(), tap_w = d.n_taps() * H;
            constexpr int64_t kHead = 4096;                       // rows of a random Q8_0 head: a float16 scale and 32 codes a block
            std::vector<uint8_t> hw((size_t) kHead * (size_t) (H / 32) * 34);
            uint32_t x = 12345;
            for (size_t b = 0; b < hw.size(); b += 34) {
                hw[b] = 0x00; hw[b + 1] = 0x1C;                   // 2^-8
                for (int i = 0; i < 32; ++i) { x = x * 1664525u + 1013904223u; hw[b + 2 + (size_t) i] = (uint8_t) (int8_t) ((int) (x >> 24) - 128 == -128 ? -127 : (int) (x >> 24) - 128); }
            }
            std::vector<float> ew((size_t) 2 * (size_t) H);
            for (size_t i = 0; i < ew.size(); ++i) ew[i] = tap_value(9, (int64_t) (i / (size_t) H), (int) (i % (size_t) H)) * 0.05f;
            uint8_t* head_dev = nullptr;
            float* embd = nullptr;
            if (cudaMalloc((void**) &head_dev, hw.size()) != cudaSuccess || cudaMalloc((void**) &embd, ew.size() * 4) != cudaSuccess) { std::printf("cudaMalloc head\n"); return 2; }
            cudaMemcpy(head_dev, hw.data(), hw.size(), cudaMemcpyHostToDevice);
            cudaMemcpy(embd, ew.data(), ew.size() * 4, cudaMemcpyHostToDevice);
            auto embed = [embd, H](const int32_t*, int n, float* out, cudaStream_t cs) {
                cudaMemcpyAsync(out, embd, (size_t) H * 4, cudaMemcpyDeviceToDevice, cs);
                for (int i = 1; i < n; ++i) cudaMemcpyAsync(out + (size_t) i * (size_t) H, embd + H, (size_t) H * 4, cudaMemcpyDeviceToDevice, cs);
            };
            std::vector<int32_t> vocab((size_t) kHead);
            for (int64_t i = 0; i < kHead; ++i) vocab[(size_t) i] = (int32_t) (i * 7 + 3);
            d.allow_wide(wide == 1);
            if (!d.bind_raw(embed, head_dev, 8, kHead, vocab, err) || !d.prepare(dev, err)) { std::printf("bind: %s\n", err.c_str()); return 2; }
            auto put = [&](int64_t p0, int64_t n) {               // the taps of rows p0 ... on the buffer that the graphs were captured on
                std::vector<float> h((size_t) n * (size_t) tap_w);
                for (int64_t r = 0; r < n; ++r)
                    for (int i = 0; i < tap_w; ++i) h[(size_t) r * (size_t) tap_w + (size_t) i] = tap_value(1, p0 + r, i);
                cudaMemcpy(dev, h.data(), h.size() * 4, cudaMemcpyHostToDevice);
            };
            auto round = [&](int64_t p0, int n, int32_t anchor, Round& out) -> bool {
                out.tok.assign(Dflash2Drafter::kDrafts, 0); out.prob.assign(Dflash2Drafter::kDrafts, 0.0f);
                put(p0, n);
                cudaDeviceSynchronize();
                const auto t0 = std::chrono::steady_clock::now();
                if (!d.draft(dev, n, p0, anchor, out.tok.data(), out.prob.data(), err)) return false;
                out.ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
                std::vector<int32_t> tk((size_t) n);
                for (int r = 0; r < n; ++r) tk[(size_t) r] = token_of(1, p0 + r);
                d.note_rows(tk.data(), n, p0);
                return d.debug_rows(out.rows, err) && d.debug_ring(out.ring, out.tags, err);
            };
            // (8 rows a call, the exact path: the rebuild at the end is compared bit for bit)
            for (int64_t p0 = 0; p0 < P; p0 += Dflash2Drafter::kRows) if (!feed(d, dev, 1, p0, std::min<int64_t>(P, p0 + Dflash2Drafter::kRows), err)) return 2;
            int64_t p = P;
            for (int n = 9; n <= 16; ++n) {
                Round a, b;
                if (wide == 1) {
                    if (!round(p, n, 77 + n, a)) { std::printf("wide round: %s\n", err.c_str()); return 2; }
                } else {
                    const int head_rows = n - Dflash2Drafter::kRows;
                    int32_t t[Dflash2Drafter::kDrafts]; float q[Dflash2Drafter::kDrafts];
                    put(p, n);
                    plain_refused += !d.draft(dev, n, p, 77 + n, t, q, err);        // without allow_wide such a round is refused, as before
                    if (!feed(d, dev, 1, p, p + head_rows, err) || !round(p + head_rows, Dflash2Drafter::kRows, 77 + n, a)) { std::printf("two steps: %s\n", err.c_str()); return 2; }
                }
                p += n;
                if (!round(p, 3, 500 + n, b)) { std::printf("round after: %s\n", err.c_str()); return 2; }      // ... and a plain round goes on from there
                p += 3;
                (wide ? got : want).push_back(std::move(a));
                (wide ? after_got : after_want).push_back(std::move(b));
            }
            vram[wide] = d.vram_bytes();
            if (wide == 1) {   // the ring log has the rows of the wide rounds: rewind over them and rebuild
                const std::vector<float> at_end = after_got.back().ring;
                if (!feed(d, dev, 1, p, p + 2100, err)) return 2;
                const std::vector<int32_t> ids = ids_of(1, p + 5);
                bool cold = false;
                d.begin_request(ids.data(), p + 5, p, &cold);
                int wt = 0;
                rebuilt_bad = count_bad(d, at_end, p + 5 - 2047, p, &wt) + (cold ? 1 : 0);
            }
            cudaFree(head_dev); cudaFree(embd);
        }
        int same_tok = 0, same_prob = 0, same_rows = 0, same_ring = 0, same_after = 0, distinct = 0;
        double ms_wide = 0, ms_plain = 0;
        auto bits = [](const std::vector<float>& a, const std::vector<float>& b) { return a.size() == b.size() && std::memcmp(a.data(), b.data(), a.size() * 4) == 0; };
        for (size_t i = 0; i < got.size(); ++i) {
            same_tok += got[i].tok == want[i].tok; same_prob += bits(got[i].prob, want[i].prob); same_rows += bits(got[i].rows, want[i].rows);
            same_ring += bits(got[i].ring, want[i].ring);
            same_after += after_got[i].tok == after_want[i].tok && bits(after_got[i].rows, after_want[i].rows) && bits(after_got[i].ring, after_want[i].ring);
            distinct += i > 0 && got[i].tok != got[i - 1].tok;
            ms_wide += got[i].ms / (double) got.size(); ms_plain += after_got[i].ms / (double) got.size();
        }
        std::printf("    a wide round %.2f ms, a plain one %.2f ms; VRAM %.1f MiB, without allow_wide %.1f MiB\n", ms_wide, ms_plain, (double) vram[1] / 1048576.0, (double) vram[0] / 1048576.0);
        check(plain_refused == 8, "without allow_wide a round of more than 8 rows is refused, and the drafter goes on");
        check(same_tok == 8 && same_prob == 8, "the drafts and their probabilities are those of the two steps");
        check(same_rows == 8, "the final rows are, bit for bit");
        check(same_ring == 8, "the ring is, bit for bit");
        check(same_after == 8, "so is the plain round after each");
        check(distinct >= 4, "(the rounds differ from each other: the comparison sees the rows)");
        check(rebuilt_bad == 0, "the ring log has the rows of the wide rounds: a rewind rebuilds them");
    }
    std::printf(g_fail == 0 ? "dflash2_ring_test: ok\n" : "dflash2_ring_test: FAILED\n");
    return g_fail == 0 ? 0 : 1;
}
