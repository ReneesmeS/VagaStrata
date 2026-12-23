// include/strata/core/ram_copy_rules.hpp - which experts the RAM copy holds while the engine runs.
//
// In the RAM copy mode (--resident-experts) the VRAM slots and the RAM copy hold different experts, and an expert that fits in
// neither is read from the model file each time a window needs it.  The start fills the RAM copy before it is known which
// experts the work needs.  Two rules give its places to the experts that need them.  The file has every expert, so an expert
// that leaves the RAM is not written anywhere:
//  - for_loan: a prompt borrows VRAM slots for its buffers.  Their experts are the most used ones.  Each takes the RAM place of
//    the least useful one (a copy from the card), so the refill after the prompt reads the RAM and not the file.
//  - follow: while an answer is written, the most used experts that only the file has take the places of the least useful ones.
// The copy also follows the free RAM (Windows; EXP-0032): `pieces_to_take` says when it gives RAM back to other programs or takes
// some, and `coldest_piece` which part goes.
//
// Only the choice is here (no GPU, no source): ram_copy_rules_test.cpp checks it on the CPU.
#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <utility>
#include <vector>

namespace strata::core::ram_copy {

/// Expert `in` of `layer` takes the RAM place of expert `out` of `out_layer` (one blob size), or a free place (`out` -1).
struct Move {
    int32_t layer, in, out_layer, out;
    int32_t slot;               ///< for_loan: the VRAM slot that holds `in`; follow: -1
    uint8_t* place = nullptr;   ///< set by the caller: a free one, or the one that `out` has left (FileExpertSource::vacate)
};

/// What the rules read.  An expert's index is layer * n_expert + expert.
struct State {
    const int32_t* slot;     ///< per expert: its VRAM slot, < 0: none
    const float* heat;       ///< per expert: how much it is used (0: not at all)
    const uint64_t* bytes;   ///< per layer: the size of an expert
    int64_t n_layers, n_expert;
};

namespace detail {
using Ranked = std::vector<std::pair<float, int32_t>>;   // (rank, expert index), the lowest rank first

inline void keep_lowest(Ranked& v, size_t n) {
    n = std::min(n, v.size());
    std::partial_sort(v.begin(), v.begin() + (std::ptrdiff_t) n, v.end());
    v.resize(n);
}

/// The experts of layers with `bytes`-sized blobs whose RAM place is needed least: the ones that a slot below `first` holds too
/// (the most used first: it stays in its slot the longest), then the least used ones.
template <class CanLeave>
Ranked leavers(const State& s, uint64_t bytes, int32_t first, size_t n, CanLeave&& can_leave) {
    Ranked v;
    for (int64_t l = 0; l < s.n_layers; ++l) {
        if (s.bytes[l] != bytes) continue;
        for (int64_t e = 0; e < s.n_expert; ++e) {
            const int64_t i = l * s.n_expert + e;
            if (s.slot[i] < first && can_leave(l, e)) v.emplace_back(s.slot[i] >= 0 ? -1.0f - s.heat[i] : s.heat[i], (int32_t) i);
        }
    }
    keep_lowest(v, n);
    return v;
}

inline Move move(const State& s, int32_t in, int32_t out, int32_t slot) {
    const int32_t n = (int32_t) s.n_expert;
    return {in / n, in % n, out / n, out % n, slot};
}

/// `f(bytes)` for each blob size of the layers (one for most models).
template <class F>
void each_size(const State& s, F&& f) {
    for (int64_t l = 0; l < s.n_layers; ++l)
        if (std::find(s.bytes, s.bytes + l, s.bytes[l]) == s.bytes + l) f(s.bytes[l]);
}
}  // namespace detail

/// Before a prompt borrows the slots >= `first`: a RAM place for each of their experts that the RAM copy does not hold.
/// `in_ram(layer, expert)`: the RAM copy holds it.  `can_leave(layer, expert)`: it holds it, in a place that the card can write.
template <class InRam, class CanLeave>
std::vector<Move> for_loan(const State& s, int32_t first, InRam&& in_ram, CanLeave&& can_leave) {
    std::vector<Move> moves;
    detail::each_size(s, [&](uint64_t bytes) {
        std::vector<int32_t> in;
        for (int64_t l = 0; l < s.n_layers; ++l)
            for (int64_t e = 0; s.bytes[l] == bytes && e < s.n_expert; ++e)
                if (s.slot[l * s.n_expert + e] >= first && !in_ram(l, e)) in.push_back((int32_t) (l * s.n_expert + e));
        const detail::Ranked out = detail::leavers(s, bytes, first, in.size(), can_leave);
        for (size_t k = 0; k < out.size(); ++k) moves.push_back(detail::move(s, in[k], out[k].second, s.slot[in[k]]));
    });
    return moves;
}

/// Between two windows: at most `cap` moves of experts that only the file has, the most used first.  The first ones take the
/// `free_places` (0 for a model with several blob sizes).  The heat of each other one is at least `min_gain` above that of the
/// expert that leaves.
template <class InRam, class CanLeave>
std::vector<Move> follow(const State& s, size_t cap, float min_gain, size_t free_places, InRam&& in_ram, CanLeave&& can_leave) {
    std::vector<Move> moves;
    detail::each_size(s, [&](uint64_t bytes) {
        detail::Ranked in;
        for (int64_t l = 0; l < s.n_layers; ++l)
            for (int64_t e = 0; s.bytes[l] == bytes && e < s.n_expert; ++e)
                if (const int64_t i = l * s.n_expert + e; s.slot[i] < 0 && (free_places > 0 || s.heat[i] >= min_gain) && !in_ram(l, e))
                    in.emplace_back(-s.heat[i], (int32_t) i);
        detail::keep_lowest(in, cap - std::min(cap, moves.size()));
        const size_t n_free = std::min(free_places, in.size());
        for (size_t k = 0; k < n_free; ++k) moves.push_back({in[k].second / (int32_t) s.n_expert, in[k].second % (int32_t) s.n_expert, -1, -1, -1});
        in.erase(in.begin(), in.begin() + (std::ptrdiff_t) n_free);
        const detail::Ranked out = detail::leavers(s, bytes, std::numeric_limits<int32_t>::max(), in.size(), can_leave);
        for (size_t k = 0; k < out.size() && -in[k].first >= std::max(0.0f, out[k].first) + min_gain; ++k)
            moves.push_back(detail::move(s, in[k].second, out[k].second, -1));
    });
    return moves;
}

/// The RAM that stays free for other programs: a new copy and each new piece leave `kRoom`; below `kFloor` pieces go back.  A request
/// needs about 1.2 GiB between the two.  With 17 GiB locked, Windows writes to the page file below about 3 GiB (EXP-0032).
constexpr uint64_t kRoom = 5ull << 30, kFloor = 7ull << 29;   // 5 GiB, 3.5 GiB

/// How many of its `pieces` the copy gives back now (< 0; the last one stays), or whether it takes one more (1).  `room`: the RAM that
/// the start left free, `kRoom` unless the user asked for another value; a smaller one lowers the limit for giving back too.
inline int pieces_to_take(uint64_t available, uint64_t piece_bytes, int pieces, bool may_grow, uint64_t room = kRoom) {
    const uint64_t floor = std::min(kFloor, room - std::min(room, kRoom - kFloor));
    if (available < floor) return -std::min(pieces - 1, (int) ((floor - available + piece_bytes - 1) / piece_bytes));
    return may_grow && available >= room + piece_bytes ? 1 : 0;
}

/// The piece whose experts are used least.  `piece(layer, expert)`: the one that has its place, < 0: none.  An expert that a slot
/// holds too does not count.
template <class Piece>
int coldest_piece(const State& s, int pieces, Piece&& piece) {
    std::vector<double> heat((size_t) pieces, 0.0);
    for (int64_t l = 0; l < s.n_layers; ++l)
        for (int64_t e = 0; e < s.n_expert; ++e)
            if (const int p = piece(l, e); p >= 0 && s.slot[l * s.n_expert + e] < 0) heat[(size_t) p] += s.heat[l * s.n_expert + e];
    return (int) (std::min_element(heat.begin(), heat.end()) - heat.begin());
}

}  // namespace strata::core::ram_copy
