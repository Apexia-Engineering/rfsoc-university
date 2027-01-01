# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks for decode.py. C150_SRC picks the folder: starter (yours) or solution."""
import decode
import numpy as np
import pytest

from mistakes import running_board, snapshots


def test_words_are_big_endian():
    raw = bytes.fromhex("0000000000000001" "0123456789abcdef")
    assert [int(v) for v in decode.words(raw)] == [1, 0x0123456789ABCDEF]
    assert [int(v) for v in decode.words(raw, 32)] == [0, 1, 0x01234567, 0x89ABCDEF]


def test_interleave():
    ports = [np.arange(256) * 8 + i for i in range(8)]
    assert np.array_equal(decode.interleave(ports), np.arange(2048))


def test_channel_frequencies():
    assert decode.channel_mhz(0) == pytest.approx(983.04)
    assert decode.channel_mhz(1) == pytest.approx(984.0)
    assert decode.channel_mhz(1023) == pytest.approx(983.04 + 1023 * 0.96)
    assert decode.channel_mhz(1024) == pytest.approx(0.0)
    assert decode.channel_mhz(2047) == pytest.approx(982.08)


def test_spectrum_has_the_tone_where_it_belongs():
    board, fpga = running_board()
    n, spec = decode.spectrum(fpga)
    assert spec.shape == (2048,) and n == fpga.read_uint("acc_cnt")
    assert abs(decode.channel_mhz(int(spec.argmax())) - 800) < 0.96 / 2 + 1e-9
    assert np.allclose(spec, board.spectrum(), atol=1)


def test_spectrum_never_mixes_two_accumulations():
    """A slow link: one pass over the eight BRAMs takes longer than half an accumulation."""
    board, fpga = running_board(acc_len=1 << 16, latency=0.004)
    for _ in range(40):
        asked = len(fpga.transport.calls)
        n, spec = decode.spectrum(fpga)
        last_bram = max(i for i, c in enumerate(fpga.transport.calls) if c[1] == "q8")
        assert last_bram > asked
        rows = [np.allclose(spec[i::8], np.floor(s[i::8]), rtol=1e-6) for s in around(board) for i in range(8)]
        assert any(all(rows[j:j + 8]) for j in range(0, len(rows), 8)), "the ports come from different accumulations"
        board.clock.sleep(0.0137)


def around(board):
    """The spectra of the last few accumulations."""
    now = board.dumps
    for d in range(4):
        board.dumps = now - d
        yield board.spectrum()
    board.dumps = now


def test_iq_is_one_clean_tone():
    board, fpga = running_board()
    x = decode.iq(*snapshots(board, fpga, together=True))
    assert len(x) == 131072 and 0.09 < abs(x).mean() < 0.11
    power = np.abs(np.fft.fft(x[:65536] * np.hanning(65536))) ** 2
    k = int(power.argmax())
    assert abs(983.04 + (k if k < 32768 else k - 65536) * 1966.08 / 65536 - 800) < 0.05
    power[np.arange(k - 4, k + 5)] = 0
    assert 10 * np.log10(power.max() / power.sum()) < -25, "lines besides the tone: are the samples in order?"


def test_the_memories_and_a_snapshot_agree():
    """The same signal through the FPGA's chain and through NumPy: same channel, tone and floor."""
    from compare import describe, from_memories, from_samples
    board, fpga = running_board()
    a = describe(from_memories(fpga))
    b = describe(from_samples(decode.iq(*snapshots(board, fpga, together=True)))[0])
    assert a[0] == b[0] and abs(a[1] - b[1]) < 0.1 and abs(a[2] - b[2]) < 0.1
