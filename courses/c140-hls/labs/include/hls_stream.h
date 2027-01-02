// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// hls_stream.h: a stand-in for the Vitis HLS header of the same name, for g++ only.
// It covers the part of hls::stream that course 140 uses, with the behaviour UG1399
// describes: in C simulation a stream is a queue with no limit, and reading it once
// removes the value. Written from the documentation; no AMD code is in it.
//
// One thing is added. Compile with -DSTREAM_BOUNDED and every stream holds at most
// DEPTH values, 2 unless the type says otherwise, as the FIFO in the hardware does. A
// full stream then blocks its writer and an empty one its reader. That only makes
// sense when each process runs in its own thread: see bounded.h and labs/stream-depth.
#ifndef COURSE140_HLS_STREAM_H
#define COURSE140_HLS_STREAM_H

#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <limits>
#include <string>

#ifdef STREAM_BOUNDED
#include "bounded.h"
#endif

namespace hls {

template <typename T, int DEPTH = 0>
class stream;

// A function that takes hls::stream<T>& accepts a stream of any depth.
template <typename T>
class stream<T, 0> {
 public:
  stream() : name_("hls::stream"), depth_(2) {}
  explicit stream(const char* name, int depth = 2) : name_(name), depth_(depth) {}
  stream(const stream&) = delete;  // UG1399: pass streams by reference
  stream& operator=(const stream&) = delete;

#ifndef STREAM_BOUNDED
  ~stream() {
    if (!q_.empty())
      std::fprintf(stderr, "WARNING: stream '%s' still holds %zu value(s)\n", name_.c_str(), q_.size());
  }
  void write(const T& v) { q_.push_back(v); note(); }
  bool write_nb(const T& v) { write(v); return true; }  // never full in C simulation
  bool full() const { return false; }
  std::size_t capacity() const { return std::numeric_limits<int>::max(); }
  T read() {
    if (q_.empty()) {
      // A processor would wait here for ever. The C test bench is one thread, so stop instead.
      std::fprintf(stderr, "ERROR: read from empty stream '%s'\n", name_.c_str());
      std::exit(3);
    }
    T v = q_.front();
    q_.pop_front();
    return v;
  }
  bool read_nb(T& v) {
    if (q_.empty()) return false;
    v = read();
    return true;
  }
  bool empty() const { return q_.empty(); }
  std::size_t size() const { return q_.size(); }
#else
  void write(const T& v) {
    bounded::lock l(bounded::mutex());
    bounded::wait(l, name_, "FULL", [&] { return q_.size() < std::size_t(depth_); });
    q_.push_back(v);
    note();
    bounded::progress();
  }
  T read() {
    bounded::lock l(bounded::mutex());
    bounded::wait(l, name_, "EMPTY", [&] { return !q_.empty(); });
    T v = q_.front();
    q_.pop_front();
    bounded::progress();
    return v;
  }
  bool empty() const { bounded::lock l(bounded::mutex()); return q_.empty(); }
  bool full() const { bounded::lock l(bounded::mutex()); return q_.size() >= std::size_t(depth_); }
  std::size_t size() const { bounded::lock l(bounded::mutex()); return q_.size(); }
  std::size_t capacity() const { return depth_; }
#endif

  void read(T& v) { v = read(); }
  void operator>>(T& v) { v = read(); }
  void operator<<(const T& v) { write(v); }

  // Not in the Vitis class: the most values this stream ever held at once.
  std::size_t peak() const { return peak_; }

 private:
  void note() { if (q_.size() > peak_) peak_ = q_.size(); }
  std::deque<T> q_;
  std::string name_;
  int depth_;
  std::size_t peak_ = 0;
};

template <typename T, int DEPTH>
class stream : public stream<T, 0> {
 public:
  stream() : stream<T, 0>("hls::stream", DEPTH) {}
  explicit stream(const char* name) : stream<T, 0>(name, DEPTH) {}
};

}  // namespace hls

#endif
