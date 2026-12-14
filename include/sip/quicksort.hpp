// Textbook quicksort (our own implementation), following Sedgewick's
// engineering advice: median-of-three pivot, Hoare-style partition that stops
// on equal keys (so many duplicates do not cause quadratic time), insertion
// sort for small sub-arrays, recursion on the smaller side only (O(log n)
// stack). No introsort fallback, no branch-avoidance tricks.
//
//   time  O(n log n) expected, O(n^2) worst case;  space O(log n)
//
// Ablation switches: median-of-3 vs. middle element, insertion cutoff.
#pragma once
#include <cstddef>
#include <utility>

#include "radix_msd.hpp"  // detail::insertion_sort

namespace sip {

struct QsConfig {
    bool median3 = true;
    size_t cutoff = 16;
};

namespace detail {

template <class T>
inline void sort3(T& a, T& b, T& c) {
    if (b < a) std::swap(a, b);
    if (c < b) {
        std::swap(b, c);
        if (b < a) std::swap(a, b);
    }
}

template <class T>
void qs_rec(T* a, ptrdiff_t lo, ptrdiff_t hi, const QsConfig& cfg) {  // [lo, hi]
    const ptrdiff_t cut = ptrdiff_t(cfg.cutoff < 2 ? 2 : cfg.cutoff);
    while (hi - lo + 1 > cut) {
        ptrdiff_t mid = lo + (hi - lo) / 2;
        if (cfg.median3) sort3(a[lo], a[mid], a[hi]);
        T pivot = a[mid];
        ptrdiff_t i = lo - 1, j = hi + 1;
        for (;;) {  // Hoare partition
            do ++i; while (a[i] < pivot);
            do --j; while (pivot < a[j]);
            if (i >= j) break;
            std::swap(a[i], a[j]);
        }
        // [lo, j] <= pivot <= [j+1, hi]
        if (j - lo < hi - j) {
            qs_rec(a, lo, j, cfg);
            lo = j + 1;
        } else {
            qs_rec(a, j + 1, hi, cfg);
            hi = j;
        }
    }
    insertion_sort(a + lo, size_t(hi - lo + 1));
}

}  // namespace detail

template <class T>
void textbook_quicksort(T* a, size_t n, const QsConfig& cfg = {}) {
    if (n < 2) return;
    detail::qs_rec(a, 0, ptrdiff_t(n) - 1, cfg);
}

}  // namespace sip
