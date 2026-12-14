// Input generators. All randomness comes from our own splitmix64 / xoshiro
// code with fixed seeds, so instances are bit-identical across compilers and
// platforms (std:: distributions are implementation-defined).
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <vector>

namespace sip {

inline uint64_t splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

struct Rng {  // xoshiro256**
    uint64_t s[4];
    explicit Rng(uint64_t seed) {
        for (int i = 0; i < 4; ++i) s[i] = splitmix64(seed + 0x1234567ULL * (i + 1));
    }
    static inline uint64_t rotl(uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }
    inline uint64_t next() {
        const uint64_t r = rotl(s[1] * 5, 7) * 9, t = s[1] << 17;
        s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3];
        s[2] ^= t; s[3] = rotl(s[3], 45);
        return r;
    }
    inline uint64_t below(uint64_t m) {  // unbiased enough for m << 2^64
        return uint64_t((__uint128_t(next()) * m) >> 64);
    }
    inline double unit() { return (next() >> 11) * 0x1.0p-53; }
};

// Zipf ranks with exponent theta (Gray et al., SIGMOD 1994; as in YCSB).
struct Zipf {
    uint64_t n;
    double theta, alpha, zetan, eta;
    Zipf(uint64_t n_, double th) : n(n_), theta(th) {
        double z = 0;
        for (uint64_t i = 1; i <= n; ++i) z += 1.0 / std::pow(double(i), theta);
        zetan = z;
        double zeta2 = 1.0 + 1.0 / std::pow(2.0, theta);
        alpha = 1.0 / (1.0 - theta);
        eta = (1 - std::pow(2.0 / n, 1 - theta)) / (1 - zeta2 / zetan);
    }
    uint64_t operator()(Rng& r) const {
        double u = r.unit(), uz = u * zetan;
        if (uz < 1.0) return 0;
        if (uz < 1.0 + std::pow(0.5, theta)) return 1;
        uint64_t v = uint64_t(n * std::pow(eta * u - eta + 1, alpha));
        return v >= n ? n - 1 : v;
    }
};

// Convert a "raw" 64-bit value into a key of type T.
//   kind 0: random bits  -> full-width random key
//   kind 1: small integer -> the integer itself (order preserved)
template <class T> inline T from_bits(uint64_t x);
template <> inline uint32_t from_bits<uint32_t>(uint64_t x) { return uint32_t(x >> 32); }
template <> inline uint64_t from_bits<uint64_t>(uint64_t x) { return x; }
template <> inline double from_bits<double>(uint64_t x) { return (x >> 11) * 0x1.0p-53; }
template <class T> inline T from_int(uint64_t i) { return T(i); }

inline const std::vector<std::string>& synthetic_dists() {
    static const std::vector<std::string> d = {
        "uniform", "zipf", "sorted", "reverse", "nearly_sorted",
        "few_unique", "sqrt_dups", "narrow16"};
    return d;
}

template <class T>
std::vector<T> generate(const std::string& dist, size_t n, uint64_t seed) {
    std::vector<T> v(n);
    Rng r(seed);
    if (dist == "uniform") {
        for (auto& x : v) x = from_bits<T>(r.next());
    } else if (dist == "zipf") {  // skewed: theta = 0.99 over n ranks, ranks hashed
        Zipf z(n, 0.99);
        uint64_t salt = splitmix64(seed);
        for (auto& x : v) x = from_bits<T>(splitmix64(z(r) ^ salt));
    } else if (dist == "sorted") {
        for (size_t i = 0; i < n; ++i) v[i] = from_int<T>(i);
    } else if (dist == "reverse") {
        for (size_t i = 0; i < n; ++i) v[i] = from_int<T>(n - i);
    } else if (dist == "nearly_sorted") {  // sorted + n/200 random swaps (~1% misplaced)
        for (size_t i = 0; i < n; ++i) v[i] = from_int<T>(i);
        for (size_t k = 0; k < n / 200 + 1; ++k) std::swap(v[r.below(n)], v[r.below(n)]);
    } else if (dist == "few_unique") {  // 16 distinct random values
        uint64_t salt = splitmix64(seed);
        for (auto& x : v) x = from_bits<T>(splitmix64(r.below(16) ^ salt));
    } else if (dist == "sqrt_dups") {  // sqrt(n) distinct random values
        uint64_t m = uint64_t(std::sqrt(double(n))) + 1, salt = splitmix64(seed);
        for (auto& x : v) x = from_bits<T>(splitmix64(r.below(m) ^ salt));
    } else if (dist == "narrow16") {  // uniform small integers in [0, 2^16)
        for (auto& x : v) x = from_int<T>(r.below(65536));
    } else {
        throw std::runtime_error("unknown distribution " + dist);
    }
    return v;
}

// SOSD files: uint64 count, then `count` keys (sorted). We draw a uniform
// random sample of n keys (with a fixed seed), which preserves the key
// distribution and yields an unsorted input.
template <class T>
std::vector<T> load_sosd_sample(const std::string& path, size_t n, uint64_t seed) {
    static std::string cached_path;  // the file is read once per process
    static std::vector<T> all;
    if (cached_path != path) {
        FILE* f = std::fopen(path.c_str(), "rb");
        if (!f) throw std::runtime_error("cannot open " + path);
        uint64_t c = 0;
        if (std::fread(&c, 8, 1, f) != 1) throw std::runtime_error("bad header " + path);
        all.assign(c, T());
        if (std::fread(all.data(), sizeof(T), c, f) != c) throw std::runtime_error("short read " + path);
        std::fclose(f);
        cached_path = path;
    }
    const uint64_t cnt = all.size();
    Rng r(seed);
    std::vector<T> v(n);
    for (auto& x : v) x = all[r.below(cnt)];
    return v;
}

}  // namespace sip
