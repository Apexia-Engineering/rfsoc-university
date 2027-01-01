// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// bounded.h: run the processes of a DATAFLOW region as threads that are joined by FIFOs
// of finite depth, and say so when none of them can move any more.
//
// Each process reads and writes its streams with blocking calls only, so whether the
// network stops, and where, does not depend on how the threads happen to be scheduled. A
// deadlock found here is one the hardware has too, if its FIFOs are this deep. The reverse is
// not quite true: a pipeline may do two writes in one clock and then needs room for both, where
// a thread does one after the other. And there is no time here. Clocks exist only in the RTL.
#ifndef COURSE140_BOUNDED_H
#define COURSE140_BOUNDED_H

#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace bounded {

using lock = std::unique_lock<std::mutex>;

struct state {
  std::mutex m;
  std::condition_variable moved;
  int running = 0;                                           // processes that are not finished
  std::map<std::string, std::pair<std::string, std::string>> blocked;  // process: (stream, FULL or EMPTY)
  unsigned long steps = 0;                                   // reads and writes that went through
};
inline state& s() { static state one; return one; }
inline std::mutex& mutex() { return s().m; }
inline std::string& self() { thread_local std::string name = "test bench"; return name; }

inline void progress() {
  s().steps++;
  s().blocked.clear();  // whoever still cannot move will say so again
  s().moved.notify_all();
}

[[noreturn]] inline void deadlock() {
  std::printf("DEADLOCK after %lu reads and writes: every process waits for another one\n", s().steps);
  for (auto& b : s().blocked)
    std::printf("  process %-10s waits on stream %-10s which is %s\n", b.first.c_str(), b.second.first.c_str(),
                b.second.second.c_str());
  std::fflush(stdout);
  std::_Exit(4);
}

template <typename Ready>
void wait(lock& l, const std::string& stream, const char* why, Ready ready) {
  while (!ready()) {
    s().blocked[self()] = {stream, why};
    if (int(s().blocked.size()) >= s().running) deadlock();
    s().moved.wait(l);
  }
}

// run({{"split", [&] { split(in, a, b); }}, {"join", [&] { join(a, b, out); }}});
inline void run(std::vector<std::pair<std::string, std::function<void()>>> processes) {
  s().running = int(processes.size());
  std::vector<std::thread> threads;
  for (auto& p : processes)
    threads.emplace_back([p] {
      self() = p.first;
      p.second();
      lock l(mutex());
      s().running--;
      s().blocked.erase(self());
      // The others may now all be waiting for this one.
      if (s().running > 0 && int(s().blocked.size()) >= s().running) deadlock();
      s().moved.notify_all();
    });
  for (auto& t : threads) t.join();
}

}  // namespace bounded

#endif
