// Key traits: map every key type to an unsigned integer whose natural order
// equals the key order. Radix sorts work on these "radix keys".
#pragma once
#include <cstdint>
#include <cstring>
#include <type_traits>

namespace sip {

template <class T> struct KeyTraits;

template <> struct KeyTraits<uint32_t> {
    using U = uint32_t;
    static constexpr int bits = 32;
    static inline U to_radix(uint32_t x) { return x; }
};

template <> struct KeyTraits<uint64_t> {
    using U = uint64_t;
    static constexpr int bits = 64;
    static inline U to_radix(uint64_t x) { return x; }
};

// IEEE-754 doubles: flip all bits of negatives, flip only the sign bit of
// non-negatives. Gives a total order consistent with operator< for non-NaN.
template <> struct KeyTraits<double> {
    using U = uint64_t;
    static constexpr int bits = 64;
    static inline U to_radix(double d) {
        uint64_t u;
        std::memcpy(&u, &d, sizeof u);
        uint64_t mask = -int64_t(u >> 63) | (uint64_t(1) << 63);
        return u ^ mask;
    }
};

}  // namespace sip
