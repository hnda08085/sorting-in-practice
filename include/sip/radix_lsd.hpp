// Least-significant-digit radix sort (our own implementation).
//
//   time  O(n * ceil(w / B))  for w-bit keys and B-bit digits
//   space O(n + 2^B)          (out-of-place: one scratch array of n keys)
//
// Engineering choices (each can be switched off for the ablation study):
//   * kOnePassHist : compute the histograms of all digits in ONE read of the
//                    input instead of one counting read per digit.
//   * skip_trivial : skip a scatter pass whose digit is identical for all keys
//                    (e.g. the high bytes of small integers or timestamps).
//   * B            : digit width (8, 11 or 16 bits), a cache/pass trade-off.
#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <memory>
#include <vector>

#include "keys.hpp"

namespace sip {

struct LsdConfig {
    int digit_bits = 8;       // 8, 11 or 16
    bool skip_trivial = true;
    bool onepass_hist = true;
    void* scratch = nullptr;  // optional caller-provided buffer of n keys
                              // (ablation: exclude allocation/page faults)
};

namespace detail {

template <class T, int B>
void lsd_sort_impl(T* a, size_t n, const LsdConfig& cfg) {
    using Tr = KeyTraits<T>;
    using U = typename Tr::U;
    constexpr int W = Tr::bits;
    constexpr int P = (W + B - 1) / B;  // number of digits
    constexpr size_t R = size_t(1) << B;
    constexpr U MASK = U(R - 1);
    if (n < 2) return;

    std::unique_ptr<T[]> owned;
    T* scratch = static_cast<T*>(cfg.scratch);
    if (!scratch) {
        owned.reset(new T[n]);
        scratch = owned.get();
    }
    std::vector<size_t> hist(cfg.onepass_hist ? P * R : R);

    if (cfg.onepass_hist) {
        size_t* h = hist.data();
        for (size_t i = 0; i < n; ++i) {
            U k = Tr::to_radix(a[i]);
            for (int p = 0; p < P; ++p) h[p * R + ((k >> (p * B)) & MASK)]++;
        }
    }

    T* src = a;
    T* dst = scratch;
    for (int p = 0; p < P; ++p) {
        const int shift = p * B;
        size_t* h = cfg.onepass_hist ? hist.data() + p * R : hist.data();
        if (!cfg.onepass_hist) {
            std::memset(h, 0, R * sizeof(size_t));
            for (size_t i = 0; i < n; ++i) h[(Tr::to_radix(src[i]) >> shift) & MASK]++;
        }
        if (cfg.skip_trivial) {
            // trivial pass: all keys share this digit
            U d0 = (Tr::to_radix(src[0]) >> shift) & MASK;
            if (h[d0] == n) continue;
        }
        // exclusive prefix sum -> bucket start offsets
        size_t sum = 0;
        for (size_t d = 0; d < R; ++d) {
            size_t c = h[d];
            h[d] = sum;
            sum += c;
        }
        for (size_t i = 0; i < n; ++i) {
            T x = src[i];
            dst[h[(Tr::to_radix(x) >> shift) & MASK]++] = x;
        }
        std::swap(src, dst);
    }
    if (src != a) std::memcpy(a, src, n * sizeof(T));
}

}  // namespace detail

template <class T>
void lsd_radix_sort(T* a, size_t n, const LsdConfig& cfg = {}) {
    switch (cfg.digit_bits) {
        case 11: detail::lsd_sort_impl<T, 11>(a, n, cfg); break;
        case 16: detail::lsd_sort_impl<T, 16>(a, n, cfg); break;
        default: detail::lsd_sort_impl<T, 8>(a, n, cfg); break;
    }
}

}  // namespace sip
