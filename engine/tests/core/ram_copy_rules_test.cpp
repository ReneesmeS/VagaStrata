// Which experts the RAM copy holds while the engine runs (strata/core/ram_copy_rules.hpp): the places for the experts of the
// VRAM slots that a prompt borrows, and the places for the most used experts that only the model file has.
#include "strata/core/ram_copy_rules.hpp"

#include <cstdint>
#include <cstdio>
#include <set>
#include <utility>
#include <vector>

using namespace strata::core::ram_copy;

namespace {
int failed = 0;
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #x); ++failed; } } while (0)

bool is(const Move& m, int32_t layer, int32_t in, int32_t out_layer, int32_t out, int32_t slot) {
    return m.layer == layer && m.in == in && m.out_layer == out_layer && m.out == out && m.slot == slot && m.place == nullptr;
}
}  // namespace

int main() {
    constexpr int32_t no = -1;
    // layer 0: 0 (slot 0) and 1 (slot 4) in VRAM; 2, 3, 4 in RAM; 5 in the file only
    // layer 1: 0 (slot 5) and 1 (slot 6) in VRAM, 1 also in RAM; 2 in RAM; 3, 4, 5 in the file only
    const std::vector<int32_t> slot = {0, 4, no, no, no, no, 5, 6, no, no, no, no};
    std::vector<float> heat = {90, 80, 30, 10, 20, 50, 95, 85, 40, 60, 0, 5};
    std::set<std::pair<int64_t, int64_t>> ram = {{0, 2}, {0, 3}, {0, 4}, {1, 1}, {1, 2}};
    const auto in_ram = [&](int64_t l, int64_t e) { return ram.count({l, e}) != 0; };
    const std::vector<uint64_t> one = {100, 100}, two = {100, 200};
    const State s{slot.data(), heat.data(), one.data(), 2, 6};

    // a loan of the slots >= 4: the least used experts of the RAM copy leave, whatever their layer.  Expert 1 of layer 1 is
    // borrowed and in RAM already: no move, and its place is not taken
    std::vector<Move> m = for_loan(s, 4, in_ram, in_ram);
    CHECK(m.size() == 2 && is(m[0], 0, 1, 0, 3, 4) && is(m[1], 1, 0, 0, 4, 5));
    // a loan of the slots >= 6: only the expert that the RAM copy holds already
    CHECK(for_loan(s, 6, in_ram, in_ram).empty());
    // the whole cache borrowed and one place that the card can write: one move
    m = for_loan(s, 0, in_ram, [](int64_t l, int64_t e) { return l == 1 && e == 2; });
    CHECK(m.size() == 1 && is(m[0], 0, 0, 1, 2, 0));

    // while an answer is written: the most used experts of the file come in; the first to leave is the one that a slot holds too
    m = follow(s, 8, 2, 0, in_ram, in_ram);
    CHECK(m.size() == 2 && is(m[0], 1, 3, 1, 1, no) && is(m[1], 0, 5, 0, 3, no));   // heat 5 comes third: not above 20
    CHECK(follow(s, 1, 2, 0, in_ram, in_ram).size() == 1);
    CHECK(follow(s, 0, 2, 0, in_ram, in_ram).empty());
    // the gain must be at least 2: 50 against 49 is not enough
    heat[2] = heat[3] = heat[4] = heat[8] = 49;
    CHECK(follow(s, 8, 2, 0, in_ram, in_ram).size() == 1);
    heat[2] = heat[3] = heat[4] = heat[8] = 20;

    // layers with different blob sizes do not exchange places
    const State t{slot.data(), heat.data(), two.data(), 2, 6};
    m = follow(t, 8, 2, 0, in_ram, in_ram);
    CHECK(m.size() == 2 && is(m[0], 0, 5, 0, 2, no) && is(m[1], 1, 3, 1, 1, no));
    m = for_loan(t, 4, in_ram, in_ram);
    CHECK(m.size() == 2 && m[0].layer == 0 && m[0].out_layer == 0 && m[1].layer == 1 && is(m[1], 1, 0, 1, 2, 5));

    // free places: the most used experts of the file take them, also one that is used little; then the exchange goes on
    m = follow(s, 8, 2, 3, in_ram, in_ram);
    CHECK(m.size() == 3 && is(m[0], 1, 3, no, no, no) && is(m[1], 0, 5, no, no, no) && is(m[2], 1, 5, no, no, no));   // heat 0 of 1, 4: no gain
    m = follow(s, 8, 2, 1, in_ram, in_ram);
    CHECK(m.size() == 2 && is(m[0], 1, 3, no, no, no) && is(m[1], 0, 5, 1, 1, no));
    CHECK(follow(s, 2, 2, 3, in_ram, in_ram).size() == 2);

    // the piece whose experts are used least goes back; expert 1 of layer 1 is in a slot too and does not count
    const auto piece = [&](int64_t l, int64_t e) { return !in_ram(l, e) ? -1 : l == 0 && e != 2 ? 0 : l == 0 ? 1 : 2; };
    CHECK(coldest_piece(s, 3, piece) == 1);   // 0: heat 40 (20 + 20), 1: 20, 2: 20 and the expert in a slot
    heat[2] = 41;
    CHECK(coldest_piece(s, 3, piece) == 2);
    heat[2] = 20;

    // the free RAM: the last piece stays, one piece comes at a time, and nothing happens between the two limits
    constexpr uint64_t G = 1ull << 30;
    CHECK(pieces_to_take(kFloor, G, 5, true) == 0 && pieces_to_take(kRoom + G - 1, G, 5, true) == 0);
    CHECK(pieces_to_take(kRoom + G, G, 5, true) == 1 && pieces_to_take(20 * G, G, 5, true) == 1 && pieces_to_take(20 * G, G, 5, false) == 0);
    CHECK(pieces_to_take(kFloor - 1, G, 5, true) == -1 && pieces_to_take(kFloor - G - 1, G, 5, false) == -2);
    CHECK(pieces_to_take(0, G, 5, true) == -4 && pieces_to_take(0, G, 2, true) == -1 && pieces_to_take(0, G, 1, true) == 0);

    // the user's own room: a smaller one lowers both limits, a larger one only the growth
    CHECK(pieces_to_take(2 * G, G, 5, true, 2 * G) == 0 && pieces_to_take(3 * G, G, 5, true, 2 * G) == 1 && pieces_to_take(G / 4, G, 5, true, 2 * G) == -1);
    CHECK(pieces_to_take(10 * G, G, 5, true, 10 * G) == 0 && pieces_to_take(11 * G, G, 5, true, 10 * G) == 1 && pieces_to_take(4 * G, G, 5, true, 10 * G) == 0);
    CHECK(pieces_to_take(0, G, 5, true, 0) == 0);

    // nothing in RAM, or nothing used yet: no move
    ram.clear();
    CHECK(for_loan(s, 0, in_ram, in_ram).empty() && follow(s, 8, 2, 0, in_ram, in_ram).empty());
    ram = {{0, 2}};
    std::fill(heat.begin(), heat.end(), 0.0f);
    CHECK(follow(s, 8, 2, 0, in_ram, in_ram).empty());

    if (failed) {
        std::fprintf(stderr, "ram_copy_rules_test: %d failed\n", failed);
        return 1;
    }
    std::printf("ram_copy_rules_test: ok\n");
    return 0;
}
