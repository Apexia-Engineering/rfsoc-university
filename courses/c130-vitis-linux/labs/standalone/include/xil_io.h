// SPDX-FileCopyrightText: 2026 Apexia LLC
// SPDX-License-Identifier: MIT
//
// Host stand-in for AMD's xil_io.h. On the chip these are single load and store instructions. Here
// each one goes to the bus model in bus.c, which finds the block that answers at that address.
#ifndef XIL_IO_H
#define XIL_IO_H
#include "xil_types.h"
#include "bus.h"

#define INLINE __inline

#define DATA_SYNC ((void)0)   // on the chip: wait until earlier accesses are done
#define INST_SYNC ((void)0)

static inline u8  Xil_In8(UINTPTR Addr)  { return (u8)bus_read(Addr, 1); }
static inline u16 Xil_In16(UINTPTR Addr) { return (u16)bus_read(Addr, 2); }
static inline u32 Xil_In32(UINTPTR Addr) { return (u32)bus_read(Addr, 4); }
static inline void Xil_Out8(UINTPTR Addr, u8 Value)   { bus_write(Addr, 1, Value); }
static inline void Xil_Out16(UINTPTR Addr, u16 Value) { bus_write(Addr, 2, Value); }
static inline void Xil_Out32(UINTPTR Addr, u32 Value) { bus_write(Addr, 4, Value); }
#endif
