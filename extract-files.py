#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

import re
import struct

import extract_utils.tools
from extract_utils.fixups_blob import (
    BlobFixupCtx,
    File,
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

QTI_CHROMATIX_MAGIC = b'QTI Chromatix Header\x00'
QTI_CRC64_POLY = 0x42F0E1EBA9EA3693
RES_ENTRY_SIZE = 472
RES_PAYLOAD_SIZE = 468
REG_ENTRY_SIZE = 60

# Fields in a 472-byte resolutionData entry that hold section-3 indices.
_RES_S3_INDEX_FIELDS = {
    2, 4, 6, 10, 12, 25, 28, 30, 32, 36, 39, 41, 43, 45, 47, 49, 51, 53,
    55, 57, 59, 61, 63, 65, 67, 69, 71, 73, 75, 77, 79, 81, 83, 85, 87, 89,
    91, 93, 95, 97, 99, 101, 103, 105, 107, 109, 111, 113, 115, 117,
}

# OVX9500 register overrides converting the 4096x2560@60 mode to 3840x2160@120.
_OVX9500_4K120_REG_OVERRIDES = {
    0x369A: 0x0F,
    0x3800: 0x01,
    0x3802: 0x03,
    0x3803: 0xA0,
    0x3804: 0x1F,
    0x3806: 0x14,
    0x3807: 0x9F,
    0x3808: 0x0F,
    0x380A: 0x08,
    0x380B: 0x70,
    0x380E: 0x03,
    0x380F: 0x41,
    0x3813: 0x09,
    0x388B: 0x08,
    0x388C: 0x0F,
    0x388E: 0x08,
    0x388F: 0x70,
    0x4640: 0x00,
    0x4641: 0xF0,
    0x4701: 0x3C,
}


def _build_crc64_table() -> list[int]:
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ QTI_CRC64_POLY if (c & 1) else (c >> 1)
        table.append(c)
    return table


_QTI_CRC64_TABLE = _build_crc64_table()


def _qti_crc64(data: bytes) -> int:
    crc = 0xFFFFFFFFFFFFFFFF
    for b in data:
        crc = _QTI_CRC64_TABLE[(crc ^ b) & 0xFF] ^ (crc >> 8)
    for b in struct.pack('<I', len(data)):
        crc = _QTI_CRC64_TABLE[(crc ^ b) & 0xFF] ^ (crc >> 8)
    return crc ^ 0xFFFFFFFFFFFFFFFF


def _find_resolution_data_section(
    s3: list[tuple[int, int, int]],
    s1: bytes,
) -> int:
    """Locate the resolutionData array entry in section 3."""
    for idx, (off, sz, ref) in enumerate(s3):
        if idx != ref or sz < RES_ENTRY_SIZE * 10 or sz % RES_ENTRY_SIZE != 0:
            continue
        count = sz // RES_ENTRY_SIZE
        if all(
            struct.unpack_from('<I', s1, off + m * RES_ENTRY_SIZE)[0]
            == RES_PAYLOAD_SIZE
            for m in range(count)
        ):
            return idx
    raise ValueError('Failed to locate resolutionData array in sensormodule')


def _find_mode_count_offset(
    s1: bytes,
    res_off: int,
    n_modes: int,
    res_s3_idx: int,
) -> int:
    """Locate the (count, res_s3_idx) pair preceding resolutionData."""
    target = struct.pack('<II', n_modes, res_s3_idx)
    for back in (8, 12):
        pos = res_off - back
        if pos >= 0 and s1[pos : pos + 8] == target:
            return pos
    pos = s1[:res_off].rfind(target)
    if pos == -1:
        raise ValueError('Failed to locate resolutionData count field')
    return pos


def _shift_reg_array(buf: bytearray, shift_fn) -> None:
    """Shift section-3 index fields inside a 60-byte register entry array."""
    for idx in range(len(buf) // REG_ENTRY_SIZE):
        base = idx * REG_ENTRY_SIZE
        for field_idx in (2, 4, 6, 9, 14):
            off = base + field_idx * 4
            val = struct.unpack_from('<I', buf, off)[0]
            struct.pack_into('<I', buf, off, shift_fn(val))


def blob_fixup_ovx9500_4k120(
    ctx: BlobFixupCtx,
    file: File,
    file_path: str,
    *args,
    **kwargs,
):
    """Clone the 4096x2560@60 OVX9500 mode into a 3840x2160@120 mode."""
    with open(file_path, 'rb') as f:
        data = f.read()

    if not data.startswith(QTI_CHROMATIX_MAGIC):
        raise ValueError(f'{file_path}: not a QTI Chromatix binary')

    total_sz = struct.unpack_from('<I', data, 0x1C)[0]
    if total_sz != len(data) - 8:
        raise ValueError(f'{file_path}: unexpected header size {total_sz}')
    if _qti_crc64(data[:total_sz]) != struct.unpack_from('<Q', data, total_sz)[0]:
        raise ValueError(f'{file_path}: input CRC64 mismatch')

    secs = {
        sid: (off, sz)
        for sid, off, sz in (
            struct.unpack_from('<III', data, 0xA8 + i * 12) for i in range(4)
        )
    }
    sec0 = data[secs[0][0] : secs[0][0] + secs[0][1]]
    sec2 = data[secs[2][0] : secs[2][0] + secs[2][1]]
    s3 = [
        struct.unpack_from('<III', data, secs[3][0] + i * 12)
        for i in range(secs[3][1] // 12)
    ]
    s1 = bytearray(data[secs[1][0] : secs[1][0] + secs[1][1]])

    res_s3_idx = _find_resolution_data_section(s3, s1)
    res_off, res_sz, _ = s3[res_s3_idx]
    n_modes = res_sz // RES_ENTRY_SIZE

    src_idx = None
    for m_idx in range(n_modes):
        mode_off = res_off + m_idx * RES_ENTRY_SIZE
        vals = struct.unpack_from('<118I', s1, mode_off)
        fps = struct.unpack_from('<d', s1, mode_off + 20 * 4)[0]
        if vals[10] < len(s3):
            b10_off, b10_sz, _ = s3[vals[10]]
        else:
            b10_off, b10_sz = 0, 0
        if b10_sz >= 0x21:
            x, y, w, h = struct.unpack_from('<IIII', s1, b10_off + 0x11)
        else:
            x = y = w = h = 0

        if fps == 120.0 and (w, h) == (3840, 2160):
            # Ensure an already-cloned 4K120 mode does not advertise HFR (1),
            # which hijacks Slow Motion (OpMode=1) from 1080p@240 / 720p@480.
            if vals[77] < len(s3):
                f77_off, f77_sz, _ = s3[vals[77]]
                if f77_sz >= 4 and struct.unpack_from('<I', s1, f77_off)[0] == 1:
                    struct.pack_into('<I', s1, f77_off, 0)
                    _write_chromatix_blob(file_path, data[:0xD8], sec0, sec2, s1, s3)
            return

        if (
            src_idx is None
            and fps == 60.0
            and vals[13:17] == (1200, 1666, 153, 4135)
            and vals[38] == 784
            and (x, y, w, h) == (0, 256, 4096, 2560)
        ):
            src_idx = m_idx

    if src_idx is None or src_idx + 1 >= n_modes:
        raise ValueError(f'{file_path}: 4096x2560@60 source mode not found')

    src_vals = list(struct.unpack_from('<118I', s1, res_off + src_idx * RES_ENTRY_SIZE))
    next_vals = struct.unpack_from('<118I', s1, res_off + (src_idx + 1) * RES_ENTRY_SIZE)
    m_start = src_vals[2]
    m_end = next_vals[2]
    m_count = m_end - m_start
    if m_count <= 0:
        raise ValueError(f'{file_path}: invalid source mode s3 range')

    count_off = _find_mode_count_offset(s1, res_off, n_modes, res_s3_idx)
    struct.pack_into('<I', s1, count_off, n_modes + 1)

    new_start = len(s3)
    delta = new_start - m_start

    def shift_idx(val: int) -> int:
        return val + delta if m_start <= val < m_end else val

    # Append updated resolutionData array with cloned 4K120 mode.
    new_res_off = len(s1)
    s1.extend(s1[res_off : res_off + res_sz])
    new_mode = list(src_vals)
    new_mode[14] = 833
    new_mode[21] = 0x405E0000  # 120.0 fps (IEEE-754 float64 high word)
    for field_idx in _RES_S3_INDEX_FIELDS:
        new_mode[field_idx] = shift_idx(new_mode[field_idx])
    s1.extend(struct.pack('<118I', *new_mode))
    s3[res_s3_idx] = (new_res_off, res_sz + RES_ENTRY_SIZE, res_s3_idx)

    # Map relative s3 indices inside the source mode for patching.
    reg_arr_off, reg_arr_sz, _ = s3[src_vals[39]]
    reg_data_k_overrides: dict[int, bytes] = {}
    matched_addrs: set[int] = set()
    for r_idx in range(reg_arr_sz // REG_ENTRY_SIZE):
        reg = struct.unpack_from('<15I', s1, reg_arr_off + r_idx * REG_ENTRY_SIZE)
        addr = reg[7]
        if addr in _OVX9500_4K120_REG_OVERRIDES:
            reg_data_k_overrides[reg[9] - m_start] = struct.pack(
                '<I', _OVX9500_4K120_REG_OVERRIDES[addr]
            )
            matched_addrs.add(addr)

    if matched_addrs != set(_OVX9500_4K120_REG_OVERRIDES):
        missing = sorted(_OVX9500_4K120_REG_OVERRIDES.keys() - matched_addrs)
        raise ValueError(f'{file_path}: missing OVX9500 registers: {missing}')

    f10_k = src_vals[10] - m_start
    f39_k = src_vals[39] - m_start
    f41_k = src_vals[41] - m_start
    f43_k = src_vals[43] - m_start
    f49_k = src_vals[49] - m_start
    f51_k = src_vals[51] - m_start
    f53_k = src_vals[53] - m_start

    child_reg_ks = {
        struct.unpack_from('<I', s1, s3[src_vals[f]][0] + 8)[0] - m_start
        for f in (41, 43, 49)
    }

    for k in range(m_count):
        o, l, r = s3[m_start + k]
        new_idx = new_start + k
        if r == 0:
            s3.append((o, l, 0))
            continue

        buf = bytearray(s1[o : o + l])
        if k in reg_data_k_overrides:
            buf[:] = reg_data_k_overrides[k]
        elif k == f10_k:
            struct.pack_into('<IIII', buf, 0x11, 128, 456, 3840, 2160)
            struct.pack_into('<IIII', buf, 0x59 + 0x11, 0, 0, 3840, 540)
            for base in (0, 89):
                val = struct.unpack_from('<I', buf, base + 8)[0]
                struct.pack_into('<I', buf, base + 8, shift_idx(val))
                for pos in range(base + 45, base + 89, 8):
                    val = struct.unpack_from('<I', buf, pos)[0]
                    struct.pack_into('<I', buf, pos, shift_idx(val))
        elif k == f39_k or k in child_reg_ks:
            _shift_reg_array(buf, shift_idx)
        elif k in (f41_k, f43_k, f49_k):
            val = struct.unpack_from('<I', buf, 8)[0]
            struct.pack_into('<I', buf, 8, shift_idx(val))
        elif k == f51_k:
            val = struct.unpack_from('<I', buf, 24)[0]
            struct.pack_into('<I', buf, 24, shift_idx(val))
        elif k == f53_k:
            for pos in range(8, len(buf), 8):
                val = struct.unpack_from('<I', buf, pos)[0]
                struct.pack_into('<I', buf, pos, shift_idx(val))
        elif l == 4:
            val = struct.unpack_from('<I', buf, 0)[0]
            struct.pack_into('<I', buf, 0, shift_idx(val))

        new_off = len(s1)
        s1.extend(buf)
        s3.append((new_off, l, new_idx))

    _write_chromatix_blob(file_path, data[:0xD8], sec0, sec2, s1, s3)


def _write_chromatix_blob(
    file_path: str,
    header_bytes: bytes,
    sec0: bytes,
    sec2: bytes,
    sec1_data: bytearray,
    s3_entries: list[tuple[int, int, int]],
) -> None:
    """Serialize modified QTI Chromatix sections and update its CRC64 footer."""
    hdr = bytearray(header_bytes)
    sec3 = b''.join(struct.pack('<III', *e) for e in s3_entries)
    sec1 = bytes(sec1_data)

    sec0_off = 0xD8
    sec3_off = sec0_off + len(sec0)
    sec2_off = sec3_off + len(sec3)
    sec1_off = sec2_off + len(sec2)
    new_total = sec1_off + len(sec1)

    struct.pack_into('<I', hdr, 0x1C, new_total)
    struct.pack_into('<III', hdr, 0xA8, 0, sec0_off, len(sec0))
    struct.pack_into('<III', hdr, 0xB4, 3, sec3_off, len(sec3))
    struct.pack_into('<III', hdr, 0xC0, 2, sec2_off, len(sec2))
    struct.pack_into('<III', hdr, 0xCC, 1, sec1_off, len(sec1))

    body = bytes(hdr) + sec0 + sec3 + sec2 + sec1
    crc = _qti_crc64(body)
    with open(file_path, 'wb') as f:
        f.write(body + struct.pack('<Q', crc))


# Clear unused stock mode-26/27 bits in the OVX9500 sensor driver library so
# cloning 4K120 into resolution index 26 does not halve FLL or force dual-LBMF.
_OVX9500_DRIVER_MODE26_PATCHES = (
    (
        bytes.fromhex('0b0490522a0080520b80a172'),
        bytes.fromhex('0b0490522a0080521f2003d5'),
    ),
    (
        bytes.fromhex('0c0698522821c41a0c80a172'),
        bytes.fromhex('0c0698522821c41a1f2003d5'),
    ),
    (
        bytes.fromhex('ac2882526ccca1728d25d41a'),
        bytes.fromhex('ac2882526c4ca0728d25d41a'),
    ),
    (
        bytes.fromhex('a48891522407a0728524cb1a'),
        bytes.fromhex('a48891522401a0728524cb1a'),
    ),
    (
        bytes.fromhex('0200000008000000110000001a000000'),
        bytes.fromhex('020000000800000011000000ffffffff'),
    ),
)


def blob_fixup_ovx9500_driver_modes(
    ctx: BlobFixupCtx,
    file: File,
    file_path: str,
    *args,
    **kwargs,
):
    """Strip stale mode-26/27 special-case masks in OVX9500 sensor driver .so."""
    with open(file_path, 'rb') as f:
        data = f.read()

    updated = data
    for old, new in _OVX9500_DRIVER_MODE26_PATCHES:
        if new in updated:
            continue
        if updated.count(old) != 1:
            raise ValueError(
                f'{file_path}: expected 1 match for {old.hex()}, found {updated.count(old)}'
            )
        updated = updated.replace(old, new, 1)

    if updated != data:
        with open(file_path, 'wb') as f:
            f.write(updated)


def blob_fixup_camx_4k120(
    ctx: BlobFixupCtx,
    file: File,
    file_path: str,
    *args,
    **kwargs,
):
    """Append 4K120 resolution and EIS entries in camxoverridesettings.txt."""
    with open(file_path, 'r', newline='', encoding='utf-8') as f:
        content = f.read()

    updated = content
    for key, value in (
        ('VideoSizeCustom', '0@8@120'),
        ('vsquality', '8@120'),
    ):
        def _append_value(match: re.Match[str], val: str = value) -> str:
            line = match.group(1)
            if re.search(rf'(?:^|[=|]){re.escape(val)}(?:\||$)', line):
                return match.group(0)
            sep = '' if line.endswith('=') else '|'
            return f'{line}{sep}{val}{match.group(2)}'

        updated, count = re.subn(
            rf'^([ \t]*{key}[ \t]*=[^\r\n]*?)([ \t]*\r?)$',
            _append_value,
            updated,
            flags=re.MULTILINE,
        )
        if count == 0:
            raise ValueError(f'{file_path}: {key} not found')

    if updated != content:
        with open(file_path, 'w', newline='', encoding='utf-8') as f:
            f.write(updated)

namespace_imports = [
    'device/xiaomi/sm8850-common',
    'hardware/qcom-caf/sm8850',
    'hardware/xiaomi',
    'vendor/qcom/opensource/commonsys-intf/display',
    'vendor/xiaomi/sm8850-common',
]

lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
}

def blob_fixup_chi_torch_shdr_guard(
    ctx: BlobFixupCtx,
    file: File,
    file_path: str,
    *args,
    **kwargs,
):
    """Guard ExtensionModule::IsSHDRPreviewCaptureUsecase against invalid camera IDs.

    CamX::HAL3Module::SubmitRequestForTorch calls OverrideProcessRequest with
    logicalCameraId = -1 (0xFFFFFFFF). Without a bounds check,
    IsSHDRPreviewCaptureUsecase reads past ExtensionModule and crashes the
    camera provider with SIGSEGV.
    """
    sig = bytes.fromhex(
        '3f2303d5'  # paciasp
        'ff8301d1'  # sub sp, sp, #0x60
        'fd7b01a9'  # stp x29, x30, [sp, #0x10]
        'f91300f9'  # str x25, [sp, #0x20]
        'f85f03a9'  # stp x24, x23, [sp, #0x30]
        'f65704a9'  # stp x22, x21, [sp, #0x40]
        'f44f05a9'  # stp x20, x19, [sp, #0x50]
        'fd430091'  # add x29, sp, #0x10
        'f403012a'  # mov w20, w1
        'f50300aa'  # mov x21, x0
    )

    def enc_b(pc: int, target: int) -> int:
        off = target - pc
        assert off % 4 == 0 and -(1 << 27) <= off < (1 << 27)
        return 0x14000000 | ((off >> 2) & 0x03FFFFFF)

    def make_stub(cave: int, resume: int) -> bytes:
        return struct.pack(
            '<7I',
            0x71003C3F,                # cmp  w1, #0xf
            0x54000068,                # b.hi +0x0c (return 0)
            0xD10183FF,                # sub  sp, sp, #0x60
            enc_b(cave + 12, resume),  # b    func_off + 8
            0x2A1F03E0,                # mov  w0, wzr
            0xD50323BF,                # autiasp
            0xD65F03C0,                # ret
        )

    with open(file_path, 'rb') as f:
        data = bytearray(f.read())

    unpatched_count = data.count(sig)
    if unpatched_count == 0:
        sig_head = sig[:4]
        sig_tail = sig[8:]
        patched_count = 0
        pos = 0
        while True:
            tail_off = data.find(sig_tail, pos)
            if tail_off == -1:
                break
            pos = tail_off + 1
            if tail_off < 8 or data[tail_off - 8 : tail_off - 4] != sig_head:
                continue
            patch_off = tail_off - 4
            branch = struct.unpack_from('<I', data, patch_off)[0]
            if (branch & 0xFC000000) != 0x14000000:
                continue
            imm26 = branch & 0x03FFFFFF
            if imm26 & (1 << 25):
                imm26 -= 1 << 26
            cave_off = patch_off + (imm26 << 2)
            if cave_off < 0 or cave_off + 28 > len(data):
                continue
            delta = tail_off - (cave_off + 12)
            if not (-(1 << 27) <= delta < (1 << 27)):
                continue
            if data[cave_off : cave_off + 28] == make_stub(cave_off, tail_off):
                patched_count += 1
        if patched_count == 1:
            return
        raise ValueError(
            f'{file_path}: expected 1 IsSHDRPreviewCaptureUsecase signature, '
            f'found 0 unpatched and {patched_count} patched'
        )
    if unpatched_count != 1:
        raise ValueError(
            f'{file_path}: expected 1 IsSHDRPreviewCaptureUsecase signature, '
            f'found {unpatched_count}'
        )

    func_off = data.index(sig)
    patch_off = func_off + 4
    resume_off = func_off + 8

    e_phoff = struct.unpack_from('<Q', data, 32)[0]
    e_phentsize = struct.unpack_from('<H', data, 54)[0]
    e_phnum = struct.unpack_from('<H', data, 56)[0]

    rx_ph = None
    for i in range(e_phnum):
        ph = e_phoff + i * e_phentsize
        p_type, p_flags, p_offset, _p_vaddr, _p_paddr, p_filesz, p_memsz, p_align = (
            struct.unpack_from('<IIQQQQQQ', data, ph)
        )
        if p_type == 1 and p_flags == 5:
            rx_ph = (ph, p_offset, p_filesz, p_memsz, p_align)
            break

    if rx_ph is None:
        raise ValueError(f'{file_path}: RX PT_LOAD segment not found')

    ph, p_offset, p_filesz, p_memsz, p_align = rx_ph
    cave_off = (p_offset + p_filesz + 15) & ~15
    page_end = (p_offset + p_filesz + p_align - 1) & ~(p_align - 1)
    stub_size = 28

    if cave_off + stub_size > page_end or any(data[cave_off : cave_off + stub_size]):
        raise ValueError(f'{file_path}: insufficient zero padding in RX segment')

    stub = make_stub(cave_off, resume_off)

    data[cave_off : cave_off + stub_size] = stub
    struct.pack_into('<I', data, patch_off, enc_b(patch_off, cave_off))

    new_sz = (cave_off + stub_size) - p_offset
    if new_sz > p_filesz:
        struct.pack_into('<Q', data, ph + 32, new_sz)
        struct.pack_into('<Q', data, ph + 40, max(p_memsz, new_sz))

    with open(file_path, 'wb') as f:
        f.write(data)


blob_fixups: blob_fixups_user_type = {
    # Keep optional object-tracker tuning out of the shell-owned directory.
    (
        'odm/lib64/libvega_common.so',
        'odm/lib64/libvega_common_ecd.so',
    ): blob_fixup()
        .binary_regex_replace(
            rb'/data/local/tmp/objecttrack_params\.json',
            b'/data/vendor/camera/objecttrack.json'.ljust(39, b'\0'),
        ),
    'vendor/etc/sensors/hals.conf': blob_fixup()
        .regex_replace(r'sensors\.qsh\.so', 'sensors.qsh_wrapper.so')
        .regex_replace(r'(?m)^(vl53l8\.hal@2\.0\.so|sensors\.ultrasoundproximity\.so)\n', ''),
    'odm/bin/hw/vendor.xiaomi.sensor.citsensorservice.aidl': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so')
        .replace_needed('android.hardware.graphics.common-V6-ndk.so',
                        'android.hardware.graphics.common-V7-ndk.so'),
    (
        'odm/etc/camera/snsc_bokeh_motiontuning.xml',
        'odm/etc/camera/snsc_enhance_motiontuning.xml',
        'odm/etc/camera/snsc_noface_motiontuning.xml',
        'odm/etc/camera/snsc_motiontuning.xml'
    ): blob_fixup()
        .regex_replace('xml=version', 'xml version'),
    (
        'vendor/lib64/libcameraopt.so',
    ): blob_fixup()
        .add_needed('libprocessgroup_shim.so'),
    (
        'odm/lib64/libAncHumanPreviewBokeh.so',
        'odm/lib64/libarcsoft_beautyshot.so',
        'odm/lib64/libMiEmojiEffect.so',
        'odm/lib64/libMiPhotoFilter.so',
        'odm/lib64/libMiVideoFilter.so',
        'odm/lib64/libpendant_wrapper.so',
        'odm/lib64/libwa_widelens_undistort.so',
    ): blob_fixup()
        .clear_symbol_version('AHardwareBuffer_allocate')
        .clear_symbol_version('AHardwareBuffer_describe')
        .clear_symbol_version('AHardwareBuffer_lockPlanes')
        .clear_symbol_version('AHardwareBuffer_release')
        .clear_symbol_version('AHardwareBuffer_unlock')
        .clear_symbol_version('AHardwareBuffer_lock')
        .clear_symbol_version('AHardwareBuffer_isSupported'),
    (
       'odm/lib64/camera/components/com.qti.node.dewarp.so',
       'odm/lib64/vendor.qti.hardware.camera.offlinecamera-service-impl.so',
    ): blob_fixup()
        .remove_needed('android.hardware.graphics.allocator-V1-ndk.so'),
    (
       'vendor/lib64/vendor.xiaomi.hardware.camera.injection-V1-ndk.so',
       'vendor/lib64/vendor.xiaomi.hardware.camera.injection-client.so',
       'vendor/lib64/vendor.xiaomi.hardware.camera.injection-service.so',
    ): blob_fixup()
        .replace_needed(
            'android.hardware.camera.device-V1-ndk.so',
            'android.hardware.camera.device-V2-ndk.so'
        ),
    (
        'odm/lib64/camera/plugins/com.xiaomi.plugin.losslessjpeg.so'
    ): blob_fixup()
        .replace_needed(
            'libdng_sdk.so',
            'libdng_sdk-myron.so'
        ),
    (
        "odm/bin/hw/vendor.qti.camera.provider-service_64",
        "odm/lib64/camera/components/com.mi.node.fd.so",
        "odm/lib64/camera/components/com.qti.node.fd.so",
        "odm/lib64/camera/dynamicplugins/com.xiaomi.plugin.mialgoallinone.so",
        "odm/lib64/camera/plugins/com.xiaomi.plugin.anchor.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.asd.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamb2y.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamformatconvertor.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamheic.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamjpeg.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcammfnr.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcammlawb.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamyuveis.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamyuvreprocess.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offcamyuvsplit.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineawbideal.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineb2y.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineehdr.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineformatconvertor.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlinehdrraw2y.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineheic.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlinei2y.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlinejpeg.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlinemfnr.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlinemlawb.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlinetintless.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlinetintlesshdr.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineyuveis.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineyuvreprocess.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineyuvsplit.so",
        "odm/lib64/camera/preloadplugins/com.xiaomi.plugin.offlineyuvwarp.so",
        "odm/lib64/com.xiaomi.plugin.ecdengine.so",
        "odm/lib64/com.xiaomi.stubv1.camx.so",
        "odm/lib64/hw/camera.qcom.core.so",
        "odm/lib64/libcamxdumpinforecorder.so",
        "odm/lib64/libmicamera_hal_core.so",
        "odm/lib64/libmicamera_aidl_provider.so",
        "odm/lib64/libsimulation.so",
    ): blob_fixup()
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v36.so'
        ),
    (
        'odm/lib64/camera/com.qti.sensormodule.myron_sunny_ovx9500_wide_i.bin',
        'odm/lib64/camera/com.qti.sensormodule.myron_aac_ovx9500_wide_ii.bin',
    ): blob_fixup()
        .call(blob_fixup_ovx9500_4k120, need_tmp_dir=False),
    (
        'odm/lib64/camera/com.qti.sensor.myron_sunny_ovx9500_wide_i.so',
        'odm/lib64/camera/com.qti.sensor.myron_aac_ovx9500_wide_ii.so',
    ): blob_fixup()
        .call(blob_fixup_ovx9500_driver_modes, need_tmp_dir=False),
    'odm/etc/camera/camxoverridesettings.txt': blob_fixup()
        .call(blob_fixup_camx_4k120, need_tmp_dir=False),
    'odm/lib64/libmicamera_adapter.so': blob_fixup()
        .binary_regex_replace(
            (
                b'\\?\x23\x03\xd5\xff\xc3\x01\xd1\xfd\\{\x04\xa9'
                b'(\xf5\\+\x00\xf9\xf4\x4f\x06\xa9\xfd\x03\x01\x91'
                b'\x55\xd0\x3b\xd5\x00\xe4\x00\x6f\xa8\x16\x40\xf9'
                b'\xa8\x83\x1f\xf8\xe8\x43\x00\x91\x20\x00\x40\xf9'
                b'\x81\xfc\xff\x90\x21\x88\x09\x91)'
            ),
            b'\x5f\x24\x03\xd5\x00\x00\x80\x52\xc0\x03\x5f\xd6\\1',
        ),
    'odm/lib64/libmialgoengine_custom.so': blob_fixup()
        .sig_replace('20 01 48 7A 21 02 02 54 00 E4 00 6F', '20 01 48 7A 1F 20 03 D5 00 E4 00 6F'),
    'odm/lib64/hw/com.qti.chi.override.so': blob_fixup()
        .call(blob_fixup_chi_torch_shdr_guard, need_tmp_dir=False),
}  # fmt: skip

module = ExtractUtilsModule(
    'myron',
    'xiaomi',
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    namespace_imports=namespace_imports,
)

if __name__ == '__main__':
    utils = ExtractUtils.device_with_common(
        module, 'sm8850-common', module.vendor
    )
    utils.run()