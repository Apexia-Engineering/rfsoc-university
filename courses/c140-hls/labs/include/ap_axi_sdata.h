// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// ap_axi_sdata.h: a stand-in for the Vitis HLS header of the same name, for g++ only.
// One beat of an AXI4-Stream with its side channels: data, keep, strb, user, last, id, dest.
// The member names and the get_ and set_ functions are the ones UG1399 documents.
// Written from the documentation; no AMD code is in it.
#ifndef COURSE140_AP_AXI_SDATA_H
#define COURSE140_AP_AXI_SDATA_H

#include <ap_int.h>

#include <cstddef>

namespace hls {

template <typename T, std::size_t WUser = 0, std::size_t WId = 0, std::size_t WDest = 0>
struct axis {
  static constexpr int BYTES = (T::width + 7) / 8;
  template <std::size_t W>
  using side = ap_uint<(W > 0 ? int(W) : 1)>;  // a channel of width 0 does not exist in the RTL

  T data;
  ap_uint<BYTES> keep;  // one bit for each byte of data: 1 means the byte counts
  ap_uint<BYTES> strb;
  side<WUser> user;
  ap_uint<1> last;      // 1 on the last beat of a packet
  side<WId> id;
  side<WDest> dest;

  T get_data() const { return data; }
  ap_uint<BYTES> get_keep() const { return keep; }
  ap_uint<BYTES> get_strb() const { return strb; }
  side<WUser> get_user() const { return user; }
  ap_uint<1> get_last() const { return last; }
  void set_data(const T& v) { data = v; }
  void set_keep(ap_uint<BYTES> v) { keep = v; }
  void set_strb(ap_uint<BYTES> v) { strb = v; }
  void set_user(side<WUser> v) { user = v; }
  void set_last(ap_uint<1> v) { last = v; }
};

}  // namespace hls

template <int WData, std::size_t WUser, std::size_t WId, std::size_t WDest>
using ap_axiu = hls::axis<ap_uint<WData>, WUser, WId, WDest>;
template <int WData, std::size_t WUser, std::size_t WId, std::size_t WDest>
using ap_axis = hls::axis<ap_int<WData>, WUser, WId, WDest>;

#endif
