#!/usr/bin/env bash
# Download the four SOSD real-world key sets (Marcus et al., VLDB 2020) and
# verify their MD5 checksums. ~4.5 GB uncompressed. Needs wget, zstd, xz, md5sum.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$ROOT/data"; cd "$ROOT/data"
DV="https://dataverse.harvard.edu/api/access/datafile/:persistentId?persistentId=doi:10.7910/DVN/JGVF9A"
get() {  # name md5 url compressed(0/1)
  if [[ -f $1 ]] && [[ $(md5sum "$1" | cut -d' ' -f1) == "$2" ]]; then echo "$1 ok"; return; fi
  case $4 in
    zst) wget -q -O - "$3" | zstd -d > "$1" ;;
    xz)  wget -q -O - "$3" | xz -d > "$1" ;;
    *)   wget -q -O "$1" "$3" ;;
  esac
  [[ $(md5sum "$1" | cut -d' ' -f1) == "$2" ]] && echo "$1 checksum ok" || { echo "$1 checksum mismatch"; exit 1; }
}
get books_200M_uint32       9f3e578671e5c0348cdddc9c68946770 "$DV/5YTV8K" zst
get fb_200M_uint64          3b0f820caa0d62150e87ce94ec989978 "$DV/EATHF7" zst
get wiki_ts_200M_uint64     4f1402b1c476d67f77d2da4955432f7d "$DV/SVN8PI" zst
get osm_cellids_200M_uint64 01666e42b2d64a55411bdc280ac9d2a3 "$DV/CTBUKT" xz
