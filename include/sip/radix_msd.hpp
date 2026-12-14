// In-place most-significant-digit radix sort ("American flag sort",
// McIlroy, Bostic & McIlroy 1993) -- our own implementation.
//
//   time  O(n * w / 8) worst case, often much less (recursion stops early)
//   space O(w/8 * 256) counters, no scratch array
//
// Engineering choices (ablation):
//   * cutoff       : buckets with <= cutoff keys are finished by insertion
//                    sort (tuned on the training set).
//   * skip_trivial : when all keys of a bucket share the next digit, move on
//                    to the following digit without permuting.
#pragma once
#include <cstddef>
#include <cstdint>
#include <utility>

#include "keys.hpp"

namespace sip {

struct MsdConfig {
    size_t cutoff = 64;
    bool skip_trivial = true;
};

namespace detail {

template <class T>
inline void insertion_sort(T* a, size_t n) {
    for (size_t i = 1; i < n; ++i) {
        T x = a[i];
        size_t j = i;
        while (j > 0 && x < a[j - 1]) {
            a[j] = a[j - 1];
            --j;
        }
        a[j] = x;
    }
}

template <class T>
void msd_rec(T* a, size_t n, int shift, const MsdConfig& cfg) {
    using Tr = KeyTraits<T>;
    using U = typename Tr::U;
    for (;;) {
        if (n <= cfg.cutoff) {
            insertion_sort(a, n);
            return;
        }
        size_t count[256] = {0};
        for (size_t i = 0; i < n; ++i) count[(Tr::to_radix(a[i]) >> shift) & 0xFF]++;

        if (cfg.skip_trivial) {
            size_t d0 = (Tr::to_radix(a[0]) >> shift) & 0xFF;
            if (count[d0] == n) {
                if (shift == 0) return;  // all keys equal
                shift -= 8;
                continue;  // tail-iterate on the next digit
            }
        }

        size_t head[256], tail[256];
        size_t s = 0;
        for (int d = 0; d < 256; ++d) {
            head[d] = s;
            s += count[d];
            tail[d] = s;
        }
        // American-flag cycle-leader permutation
        for (int d = 0; d < 256; ++d) {
            while (head[d] < tail[d]) {
                T x = a[head[d]];
                size_t dx = (Tr::to_radix(x) >> shift) & 0xFF;
                while (dx != size_t(d)) {
                    std::swap(x, a[head[dx]++]);
                    dx = (Tr::to_radix(x) >> shift) & 0xFF;
                }
                a[head[d]++] = x;
            }
        }
        if (shift == 0) return;
        size_t start = 0;
        for (int d = 0; d < 256; ++d) {
            if (count[d] > 1) msd_rec(a + start, count[d], shift - 8, cfg);
            start += count[d];
        }
        return;
    }
}

}  // namespace detail

template <class T>
void msd_radix_sort(T* a, size_t n, const MsdConfig& cfg = {}) {
    if (n < 2) return;
    detail::msd_rec(a, n, KeyTraits<T>::bits - 8, cfg);
}

}  // namespace sip
