// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Runs tb_avg4 under Verilator and writes coverage.dat when it ends. `verilator --binary` makes
// a main() by itself, but that one does not save coverage.

#include <memory>

#include "Vtb_avg4.h"
#include "verilated.h"
#include "verilated_cov.h"

int main(int argc, char** argv) {
    auto context = std::make_unique<VerilatedContext>();
    context->commandArgs(argc, argv);
    auto top = std::make_unique<Vtb_avg4>(context.get());
    while (!context->gotFinish()) {
        top->eval();
        if (!top->eventsPending()) break;
        context->time(top->nextTimeSlot());
    }
    top->final();
    context->coveragep()->write("coverage.dat");
    return context->gotFinish() ? 0 : 1;
}
