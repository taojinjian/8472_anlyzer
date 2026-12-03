# -*- coding: utf-8 -*-
"""SFF-8024 Rev 4.13 / SFF-8472 Rev 12.5a 全部代码表与位域定义。

单一数据来源: 解析逻辑不内联任何码值, 升级规范时只改本文件。
每张表头部注明规范出处页码, 便于对照 PDF 校对。

双语描述约定: "中文 (English)"; 未收录的码统一由 lookup() 输出 "未知/保留 (XXh)"。
"""

from __future__ import annotations

# =========================================================================
# 单字节/多字节 "值 → 含义" 表   dict[int, str]
# =========================================================================

# SFF-8024 Table 4-1 Identifier Values (Rev 4.13, p17)
IDENTIFIER: dict[int, str] = {
    0x00: "未知或未指定 (Unknown or unspecified)",
    0x01: "GBIC",
    0x02: "焊接在主板上的模块/连接器 (使用 SFF-8472)",
    0x03: "SFP/SFP+/SFP28 及后续 (SFF-8472 管理接口)",
    0x04: "300 pin XBI",
    0x05: "XENPAK",
    0x06: "XFP",
    0x07: "XFF",
    0x08: "XFP-E",
    0x09: "XPAK",
    0x0A: "X2",
    0x0B: "DWDM-SFP/SFP+ (不使用 SFF-8472)",
    0x0C: "QSFP (INF-8438)",
    0x0D: "QSFP+ 及后续 (SFF-8636/SFF-8436 管理接口)",
    0x0E: "CXP 及后续",
    0x0F: "Shielded Mini Multilane HD 4X",
    0x10: "Shielded Mini Multilane HD 8X",
    0x11: "QSFP28 及后续 (SFF-8636 管理接口)",
    0x12: "CXP2 (aka CXP28) 及后续",
    0x13: "CDFP (Style 1/Style 2) INF-TA-1003",
    0x14: "Shielded Mini Multilane HD 4X 扇出线缆",
    0x15: "Shielded Mini Multilane HD 8X 扇出线缆",
    0x16: "CDFP (Style 3) INF-TA-1003",
    0x17: "microQSFP",
    0x18: "QSFP-DD 双密度 8X 可插拔收发器",
    0x19: "OSFP 8X 可插拔收发器",
    0x1A: "SFP-DD 双密度 2X 可插拔收发器 (SFP-DD 管理接口)",
    0x1B: "DSFP 双 SFP 可插拔收发器",
    0x1C: "x4 MiniLink/OcuLink",
    0x1D: "x8 MiniLink",
    0x1E: "QSFP+ 及后续 (CMIS 管理接口)",
    0x1F: "SFP-DD 双密度 2X (CMIS 管理接口)",
    0x20: "SFP+ 及后续 (CMIS 管理接口)",
    0x21: "OSFP-XD (CMIS 管理接口)",
    0x22: "OIF-ELSFP (CMIS 管理接口)",
    0x23: "CDFP (x4 PCIe) SFF-TA-1032 (CMIS)",
    0x24: "CDFP (x8 PCIe) SFF-TA-1032 (CMIS)",
    0x25: "CDFP (x16 PCIe) SFF-TA-1032 (CMIS)",
    # 0x26-0x7F 保留; 0x80-0xFF 厂商自定义 (由 lookup 统一提示)
}

# SFF-8472 Table 5-2 Physical Device Extended Identifier Values (Rev 12.5a, p22)
EXT_IDENTIFIER: dict[int, str] = {
    0x00: "GBIC 定义未指定或不合规 (见产品规格书)",
    0x01: "GBIC 符合 MOD_DEF 1",
    0x02: "GBIC 符合 MOD_DEF 2",
    0x03: "GBIC 符合 MOD_DEF 3",
    0x04: "GBIC/SFP 功能仅由 2-wire 接口 ID 定义 (SFP 应设为 04h)",
    0x05: "GBIC 符合 MOD_DEF 5",
    0x06: "GBIC 符合 MOD_DEF 6",
    0x07: "GBIC 符合 MOD_DEF 7",
    # 0x08-0xFF 保留
}

# SFF-8024 Table 4-3 Connector Types (Rev 4.13, p19)
CONNECTOR: dict[int, str] = {
    0x00: "未知或未指定 (Unknown or unspecified)",
    0x01: "SC",
    0x02: "FC Style 1 铜缆连接器",
    0x03: "FC Style 2 铜缆连接器",
    0x04: "BNC/TNC",
    0x05: "FC 同轴连接头",
    0x06: "Fiber Jack",
    0x07: "LC",
    0x08: "MT-RJ",
    0x09: "MU",
    0x0A: "SG",
    0x0B: "光尾纤 (Optical Pigtail)",
    0x0C: "MPO 1x12",
    0x0D: "MPO 2x16",
    # 0x0E-0x1F 保留
    0x20: "HSSDC II",
    0x21: "铜尾纤 (Copper pigtail)",
    0x22: "RJ45",
    0x23: "无可分离连接器",
    0x24: "MXC 2x16",
    0x25: "CS 光连接器",
    0x26: "SN 光连接器 (原 Mini CS)",
    0x27: "MPO 2x12",
    0x28: "MPO 1x16",
    # 0x29-0x7F 保留; 0x80-0xFF 厂商自定义
}

# SFF-8024 Table 4-2 Encoding Values (Rev 4.13, p18)
ENCODING: dict[int, str] = {
    0x00: "未指定 (Unspecified)",
    0x01: "8B/10B",
    0x02: "4B/5B",
    0x03: "NRZ",
    0x04: "Manchester",
    0x05: "SONET 加扰 (SONET Scrambled)",
    0x06: "64B/66B",
    0x07: "256B/257B (FEC 转码)",
    0x08: "PAM4",
    # 0x09-0xFF 保留
}

# SFF-8024 Table 4-4 Extended Specification Compliance Codes (Rev 4.13, p20-22)
EXT_SPEC_COMPLIANCE: dict[int, str] = {
    0x00: "未指定 (Unspecified)",
    0x01: "100G AOC 有源光缆(重定时)或 25GAUI C2M AOC, 最差 BER 5×10⁻⁵",
    0x02: "100GBASE-SR4 或 25GBASE-SR",
    0x03: "100GBASE-LR4 或 25GBASE-LR",
    0x04: "100GBASE-ER4 或 25GBASE-ER",
    0x05: "100GBASE-SR10",
    0x06: "100G CWDM4",
    0x07: "100G PSM4 并行单模",
    0x08: "100G ACC 有源铜缆(重定时)或 25GAUI C2M ACC, 最差 BER 5×10⁻⁵",
    0x09: "已废弃 (100G CWDM4 MSA 要求 FEC 之前分配)",
    # 0x0A 保留
    0x0B: "100GBASE-CR4 / 25GBASE-CR CA-25G-L 或 50GBASE-CR2 (RS Clause91 FEC)",
    0x0C: "25GBASE-CR CA-25G-S 或 50GBASE-CR2 (BASE-R Clause74 FEC)",
    0x0D: "25GBASE-CR CA-25G-N 或 50GBASE-CR2 (无 FEC)",
    0x0E: "10 Mb/s 单对以太网 (802.3cg Clause 146/147, 1000 m 铜缆)",
    # 0x0F 保留
    0x10: "40GBASE-ER4",
    0x11: "4×10GBASE-SR",
    0x12: "40G PSM4 并行单模",
    0x13: "G959.1 profile P1I1-2D1 (10709 MBd, 2 km, 1310 nm SM)",
    0x14: "G959.1 profile P1S1-2D2 (10709 MBd, 40 km, 1550 nm SM)",
    0x15: "G959.1 profile P1L1-2D2 (10709 MBd, 80 km, 1550 nm SM)",
    0x16: "10GBASE-T (SFI 电气接口)",
    0x17: "100G CLR4",
    0x18: "100G AOC(重定时)或 25GAUI C2M AOC, 最差 BER ≤10⁻¹²",
    0x19: "100G ACC(重定时)或 25GAUI C2M ACC, 最差 BER ≤10⁻¹²",
    0x1A: "100GE-DWDM2 (1550 nm DWDM 双波长, 最长 80 km)",
    0x1B: "100G 1550nm WDM (4 波长)",
    0x1C: "10GBASE-T 短距 (30 m)",
    0x1D: "5GBASE-T",
    0x1E: "2.5GBASE-T",
    0x1F: "40G SWDM4",
    0x20: "100G SWDM4",
    0x21: "100G PAM4 BiDi",
    0x22: "4WDM-10 MSA (100G CWDM4 的 10 km 版, 含 RS(528,514) FEC)",
    0x23: "4WDM-20 MSA (100GBASE-LR4 的 20 km 版, 含 RS(528,514) FEC)",
    0x24: "4WDM-40 MSA (40 km, APD 接收, 含 RS(528,514) FEC)",
    0x25: "100GBASE-DR (Clause 140), CAUI-4 (无 FEC)",
    0x26: "100G-FR / 100GBASE-FR1 (Clause 140), CAUI-4",
    0x27: "100G-LR / 100GBASE-LR1 (Clause 140), CAUI-4",
    0x28: "100GBASE-SR1 (Clause 167), CAUI-4",
    0x29: "100GBASE-SR1 / 200GBASE-SR2 / 400GBASE-SR4 (Clause 167)",
    0x2A: "100GBASE-FR1 (Clause 140) 或 400GBASE-DR4-2 (Clause 124)",
    0x2B: "100GBASE-LR1 (Clause 140)",
    0x2C: "100G-LR1-20 MSA, CAUI-4",
    0x2D: "100G-ER1-30 MSA, CAUI-4",
    0x2E: "100G-ER1-40 MSA, CAUI-4",
    0x2F: "100G-LR1-20 MSA",
    0x30: "有源铜缆 (50GAUI/100GAUI-2/200GAUI-4 C2M), 最差 BER ≤10⁻⁶",
    0x31: "有源光缆 (50GAUI/100GAUI-2/200GAUI-4 C2M), 最差 BER ≤10⁻⁶",
    0x32: "有源铜缆 (50GAUI/100GAUI-2/200GAUI-4 C2M), ACC 最差 BER ≤2.6×10⁻⁴",
    0x33: "有源光缆 (50GAUI/100GAUI-2/200GAUI-4 C2M), AOC 最差 BER ≤2.6×10⁻⁴",
    0x34: "100G-ER1-30 MSA",
    0x35: "100G-ER1-40 MSA",
    0x36: "100GBASE-VR1 / 200GBASE-VR2 / 400GBASE-VR4 (Clause 167)",
    0x37: "10GBASE-BR (Clause 158)",
    0x38: "25GBASE-BR (Clause 159)",
    0x39: "50GBASE-BR (Clause 160)",
    0x3A: "100GBASE-VR1 (Clause 167), CAUI-4",
    # 0x3B-0x3E 保留
    0x3F: "100GBASE-CR1 / 200GBASE-CR2 / 400GBASE-CR4 (802.3ck Clause 162)",
    0x40: "50GBASE-CR / 100GBASE-CR2 / 200GBASE-CR4",
    0x41: "50GBASE-SR / 100GBASE-SR2 / 200GBASE-SR4",
    0x42: "50GBASE-FR 或 200GBASE-DR4",
    0x43: "200GBASE-FR4",
    0x44: "200G 1550 nm PSM4",
    0x45: "50GBASE-LR",
    0x46: "200GBASE-LR4",
    0x47: "400GBASE-DR4 (Clause 124), 400GAUI-4 C2M",
    0x48: "400GBASE-FR4 (Clause 151)",
    0x49: "400GBASE-LR4-6 (Clause 151)",
    0x4A: "50GBASE-ER (Clause 139)",
    0x4B: "400G-LR4-10",
    0x4C: "400GBASE-ZR (P802.3cw Clause 156), 已废弃",
    # 0x4D-0x7E 保留
    0x7F: "256GFC-SW4 (FC-PI-7P)",
    0x80: "64GFC (FC-PI-7)",
    0x81: "128GFC (FC-PI-8)",
    # 0x82-0xFF 保留
}

# SFF-8472 Table 5-6 Rate Identifier (Rev 12.5a, p27)
RATE_IDENTIFIER: dict[int, str] = {
    0x00: "未指定 (Unspecified)",
    0x01: "SFF-8079 (4/2/1G Rate_Select 与 AS0/AS1)",
    0x02: "SFF-8431 (8/4/2G 仅 Rx Rate_Select)",
    0x03: "未指定*",
    0x04: "SFF-8431 (8/4/2G 仅 Tx Rate_Select)",
    0x05: "未指定*",
    0x06: "SFF-8431 (8/4/2G 独立 Rx 与 Tx Rate_select)",
    0x07: "未指定*",
    0x08: "FC-PI-5 (16/8/4G 仅 Rx Rate_select)",
    0x09: "未指定*",
    0x0A: "FC-PI-5 (16/8/4G 独立 Rx/Tx Rate_select)",
    0x0B: "未指定*",
    0x0C: "FC-PI-6 (32/16/8G 独立 Rx/Tx Rate_Select)",
    0x0D: "未指定*",
    0x0E: "10/8G Rx/Tx Rate_Select (控制内部信号整形器/重定时器/CDR 锁定模式)",
    0x0F: "未指定*",
    0x10: "FC-PI-7 (64/32/16G 独立 Rx/Tx Rate Select)",
    0x11: "未指定*",
    # 0x12-0x1F 保留
    0x20: "基于 PMD 的速率选择 (A0h 字节 36 与 A2h 字节 67)",
    # 0x21-0xFF 保留
}
RATE_ID_UNSPEC_NOTE = "* LSB 保留用于未指定或 SFF-8079 (4/2/1G) 兼容"

# SFF-8472 Table 8-8 SFF-8472 Compliance (Rev 12.5a, p35)
SFF8472_REV: dict[int, str] = {
    0x00: "未定义 (不应用于 Rev 9.3 及以后的模块)",
    0x01: "Rev 9.3",
    0x02: "Rev 9.5",
    0x03: "Rev 10.2",
    0x04: "Rev 10.4",
    0x05: "Rev 11.0",
    0x06: "Rev 11.3",
    0x07: "Rev 11.4",
    0x08: "Rev 12.3",
    0x09: "Rev 12.4",
    0x0A: "Rev 12.5",
    # 0x0B-0xFF 保留
}

# =========================================================================
# 位域表:  dict[字节偏移(页内), dict[位号, 含义]]
# =========================================================================

# SFF-8472 Table 5-3 Transceiver Compliance Codes (Rev 12.5a, p23)
BITS_COMPLIANCE: dict[int, dict[int, str]] = {
    3: {  # 10G 以太网 + InfiniBand
        7: "10GBASE-ER",
        6: "10GBASE-LRM",
        5: "10GBASE-LR",
        4: "10GBASE-SR",
        3: "1X SX",
        2: "1X LX",
        1: "1X 铜缆有源 (Copper Active)",
        0: "1X 铜缆无源 (Copper Passive)",
    },
    4: {  # ESCON + SONET
        7: "ESCON MMF, 1310 nm LED",
        6: "ESCON SMF, 1310 nm Laser",
        5: "OC-192 短距离 (SR)",
        4: "SONET reach specifier 位 1",
        3: "SONET reach specifier 位 2",
        2: "OC-48 长距离 (LR)",
        1: "OC-48 中距离 (IR)",
        0: "OC-48 短距离 (SR)",
    },
    5: {  # SONET (续)
        7: "保留",
        6: "OC-12 单模长距离 (LR)",
        5: "OC-12 单模中距离 (IR)",
        4: "OC-12 短距离 (SR)",
        3: "保留",
        2: "OC-3 单模长距离 (LR)",
        1: "OC-3 单模中距离 (IR)",
        0: "OC-3 短距离 (SR)",
    },
    6: {  # 以太网
        7: "BASE-PX",
        6: "BASE-BX10",
        5: "100BASE-FX",
        4: "100BASE-LX/LX10",
        3: "1000BASE-T",
        2: "1000BASE-CX",
        1: "1000BASE-LX",
        0: "1000BASE-SX",
    },
    7: {  # FC 链路长度
        7: "超长距离 (V)",
        6: "短距离 (S)",
        5: "中距离 (I)",
        4: "长距离 (L)",
        3: "中等距离 (M)",
    },
    8: {  # FC 技术 + SFP+ 线缆技术
        7: "机内电气互连 (EL)",
        6: "无 OFC 短波激光 (SN)",
        5: "带 OFC 短波激光 (SL)",
        4: "长波激光 (LL)",
        3: "有源线缆 (Active Cable)",
        2: "无源线缆 (Passive Cable)",
        1: "保留",
        0: "保留",
    },
    9: {  # FC 传输介质
        7: "双轴电缆 (TW)",
        6: "双绞线 (TP)",
        5: "微型同轴 (MI)",
        4: "视频同轴 (TV)",
        3: "62.5µm 多模 (M6)",
        2: "50µm 多模 (M5, M5E)",
        1: "保留",
        0: "单模 (SM)",
    },
    10: {  # FC 速度
        7: "1200 MBytes/s",
        6: "800 MBytes/s",
        5: "1600 MBytes/s",
        4: "400 MBytes/s",
        3: "3200 MBytes/s",
        2: "200 MBytes/s",
        1: "见字节 62 FC Speed 2",
        0: "100 MBytes/s",
    },
}

# SFF-8472 Table 5-3 字节 62: Fibre Channel Speed 2 (Rev 12.5a, p23)
BITS_FC_SPEED2: dict[int, str] = {0: "64 GFC (64GFC)"}

# SFF-8472 Table 8-3 Option Values (Rev 12.5a, p31)
BITS_OPTIONS: dict[int, dict[int, str]] = {
    64: {
        7: "保留",
        6: "高功率等级声明 (功率等级 4, 最大功率见 A2h 字节 66)",
        5: "高功率等级声明 (功率等级 3 或 4)",
        4: "已实现分页 (A2h 字节 127 用于页选择)",
        3: "内置 Retimer 或 CDR",
        2: "制冷型发射机 (Cooled Transceiver)",
        1: "功率等级声明 (功率等级 2)",
        0: "线性接收输出 (Linear Receiver Output)",
    },
    65: {
        7: "RDT 已实现 (接收判决门限)",
        6: "可调谐发射机 (SFF-8690)",
        5: "RATE_SELECT 功能已实现",
        4: "TX_DISABLE 已实现",
        3: "TX_FAULT 信号已实现",
        2: "LOS 已实现 (信号与 SFP MSA 标准定义相反, 非标准行为)",
        1: "Rx_LOS 已实现 (按 SFF-8419 定义)",
        0: "存在附加页面 (00/01h 与 02h 之外, 需进一步发现)",
    },
}

# SFF-8472 Table 8-5 Diagnostic Monitoring Type, 字节 92 (Rev 12.5a, p33)
BITS_DIAG_TYPE: dict[int, str] = {
    7: "保留 (旧诊断实现, 合规须为 0)",
    6: "已实现数字诊断监控 (DDM)",
    5: "内部校准",
    4: "外部校准 (0 → A2h 字节 56-91 为增强控制选项)",
    3: "接收功率测量类型 (1=平均功率, 0=OMA)",
    2: "访问 A2h 需地址切换",
    1: "远程性能监控寄存器 (RPM)",
    0: "保留",
}

# SFF-8472 Table 8-6 Enhanced Options, 字节 93 (Rev 12.5a, p34)
BITS_ENH_OPTIONS: dict[int, str] = {
    7: "已实现告警/警告标志",
    6: "已实现软 TX_DISABLE 控制与监控",
    5: "已实现软 TX_FAULT 监控",
    4: "已实现软 RX_LOS 监控",
    3: "已实现软 RATE_SELECT 控制与监控",
    2: "已实现 Application Select 控制 (SFF-8079, 遗留)",
    1: "已实现软速率选择控制 (SFF-8431)",
    0: "保留",
}

# SFF-8472 Table 8-1 Passive Cable Specification Compliance (Rev 12.5a, p30)
BITS_CABLE_PASSIVE: dict[tuple[int, int], str] = {
    (60, 7): "保留", (60, 6): "保留",
    (60, 5): "保留 (SFF-8461)", (60, 4): "保留 (SFF-8461)", (60, 3): "保留 (SFF-8461)",
    (60, 2): "保留 (SFF-8461)",
    (60, 1): "符合 FC-PI-4 附录 H",
    (60, 0): "符合 SFF-8431 附录 E",
    (61, 7): "保留", (61, 6): "保留", (61, 5): "保留", (61, 4): "保留",
    (61, 3): "保留", (61, 2): "保留", (61, 1): "保留", (61, 0): "保留",
}

# SFF-8472 Table 8-2 Active Cable Specification Compliance (Rev 12.5a, p30)
BITS_CABLE_ACTIVE: dict[tuple[int, int], str] = {
    (60, 7): "保留", (60, 6): "保留", (60, 5): "保留", (60, 4): "保留",
    (60, 3): "符合 FC-PI-4 限幅 (Limiting)",
    (60, 2): "符合 SFF-8431 限幅 (Limiting)",
    (60, 1): "符合 FC-PI-4 附录 H",
    (60, 0): "符合 SFF-8431 附录 E",
    (61, 7): "保留", (61, 6): "保留", (61, 5): "保留", (61, 4): "保留",
    (61, 3): "保留", (61, 2): "保留", (61, 1): "保留", (61, 0): "保留",
}

# SFF-8472 Table 6-1 Cable Length, Additional, 字节 19 bits 7-6 (Rev 12.5a, p29)
CABLE_LENGTH_MULTIPLIER: dict[int, float] = {0: 0.1, 1: 1.0, 2: 10.0, 3: 100.0}

# A2h —— SFF-8472 Table 9-16 状态位, 字节 110 (Rev 12.5a, p46)
BITS_STATUS_110: dict[int, str] = {
    7: "TX Disable 引脚状态",
    6: "软 TX Disable 选择",
    5: "RS(1) 状态",
    4: "Rate_Select (RS0) 状态",
    3: "软 Rate_Select (软 RS(0)) 选择",
    2: "TX Fault 状态",
    1: "Rx_LOS 状态",
    0: "Data_Not_Ready (数据未就绪)",
}

# SFF-8472 Table 9-17 Alarm Flag Bits, 字节 112/113 (Rev 12.5a, p47)
BITS_ALARM_112: dict[int, str] = {
    7: "温度高告警", 6: "温度低告警", 5: "电压高告警", 4: "电压低告警",
    3: "偏置高告警", 2: "偏置低告警", 1: "TX 功率高告警", 0: "TX 功率低告警",
}
BITS_ALARM_113: dict[int, str] = {
    7: "RX 功率高告警", 6: "RX 功率低告警", 5: "激光温度高告警 (可选)",
    4: "激光温度低告警", 3: "TEC 电流高告警", 2: "TEC 电流低告警",
    1: "保留告警", 0: "保留告警",
}

# SFF-8472 Table 9-17 Warning Flag Bits, 字节 116/117 (Rev 12.5a, p47-48)
BITS_WARNING_116: dict[int, str] = {
    7: "温度高警告", 6: "温度低警告", 5: "电压高警告", 4: "电压低警告",
    3: "偏置高警告", 2: "偏置低警告", 1: "TX 功率高警告", 0: "TX 功率低警告",
}
BITS_WARNING_117: dict[int, str] = {
    7: "RX 功率高警告", 6: "RX 功率低警告", 5: "激光温度高警告 (可选)",
    4: "激光温度低警告", 3: "TEC 电流高警告", 2: "TEC 电流低警告",
    1: "保留警告", 0: "保留警告",
}

# SFF-8472 Table 10-1 Extended Module Control/Status, 字节 118/119 (Rev 12.5a, p50-51)
BITS_EXT_STATUS_118: dict[int, str] = {
    7: "保留", 6: "保留", 5: "保留",
    4: "自适应输入 EQ 失败标志 (Adaptive Input EQ Fail)",
    3: "软 RS(1) 选择",
    2: "功率等级 4 使能",
    1: "功率等级运行状态",
    0: "功率等级选择",
}
BITS_EXT_STATUS_119: dict[int, str] = {
    7: "保留", 6: "保留", 5: "保留",
    4: "PAM4 模式 Tx 配置完成",
    3: "PAM4 模式 Rx 配置完成",
    2: "64GFC 模式",
    1: "Tx CDR 失锁 (可选)",
    0: "Rx CDR 失锁 (可选)",
}

# =========================================================================
# 结构化布局常量 (供 parser 循环使用)
# =========================================================================

# SFF-8472 Table 9-5 Alarm and Warning Thresholds (Rev 12.5a, p39)
# (起始地址, 名称, 参数键) —— 参数键用于 calib.convert 换算
THRESHOLDS: list[tuple[int, str, str]] = [
    (0,  "温度高告警 (Temp High Alarm)",          "temp"),
    (2,  "温度低告警 (Temp Low Alarm)",           "temp"),
    (4,  "温度高警告 (Temp High Warning)",        "temp"),
    (6,  "温度低警告 (Temp Low Warning)",         "temp"),
    (8,  "电压高告警 (Voltage High Alarm)",       "voltage"),
    (10, "电压低告警 (Voltage Low Alarm)",        "voltage"),
    (12, "电压高警告 (Voltage High Warning)",     "voltage"),
    (14, "电压低警告 (Voltage Low Warning)",      "voltage"),
    (16, "偏置高告警 (Bias High Alarm)",          "bias"),
    (18, "偏置低告警 (Bias Low Alarm)",           "bias"),
    (20, "偏置高警告 (Bias High Warning)",        "bias"),
    (22, "偏置低警告 (Bias Low Warning)",         "bias"),
    (24, "TX 功率高告警 (TX Pwr High Alarm)",     "tx_power"),
    (26, "TX 功率低告警 (TX Pwr Low Alarm)",      "tx_power"),
    (28, "TX 功率高警告 (TX Pwr High Warning)",   "tx_power"),
    (30, "TX 功率低警告 (TX Pwr Low Warning)",    "tx_power"),
    (32, "RX 功率高告警 (RX Pwr High Alarm)",     "rx_power"),
    (34, "RX 功率低告警 (RX Pwr Low Alarm)",      "rx_power"),
    (36, "RX 功率高警告 (RX Pwr High Warning)",   "rx_power"),
    (38, "RX 功率低警告 (RX Pwr Low Warning)",     "rx_power"),
    (40, "激光温度高告警 (Laser Temp High, 可选)", "laser_temp"),
    (42, "激光温度低告警 (Laser Temp Low, 可选)",  "laser_temp"),
    (44, "激光温度高警告 (Laser Temp High Warn)", "laser_temp"),
    (46, "激光温度低警告 (Laser Temp Low Warn)",  "laser_temp"),
    (48, "TEC 电流高告警 (TEC High Alarm, 可选)",  "tec"),
    (50, "TEC 电流低告警 (TEC Low Alarm, 可选)",   "tec"),
    (52, "TEC 电流高警告 (TEC High Warning)",     "tec"),
    (54, "TEC 电流低警告 (TEC Low Warning)",      "tec"),
]

# SFF-8472 Table 9-6 Calibration Constants (Rev 12.5a, p40)
# (起始地址, 名称, 格式): f32 = IEEE-754 单精度大端; u8_8 = 无符号定点; s16 = 有符号
EXT_CAL_LAYOUT: list[tuple[int, str, str]] = [
    (56, "Rx_PWR(4)  [AD⁴ 系数]", "f32"),
    (60, "Rx_PWR(3)  [AD³ 系数]", "f32"),
    (64, "Rx_PWR(2)  [AD² 系数]", "f32"),
    (68, "Rx_PWR(1)  [AD¹ 系数]", "f32"),
    (72, "Rx_PWR(0)  [常数项]",   "f32"),
    (76, "Tx_I 斜率 (Slope)",     "u8_8"),
    (78, "Tx_I 偏移 (Offset)",    "s16"),
    (80, "Tx_PWR 斜率 (Slope)",   "u8_8"),
    (82, "Tx_PWR 偏移 (Offset)",  "s16"),
    (84, "T 斜率 (Slope)",        "u8_8"),
    (86, "T 偏移 (Offset)",       "s16"),
    (88, "V 斜率 (Slope)",        "u8_8"),
    (90, "V 偏移 (Offset)",       "s16"),
]

# SFF-8472 Table 9-11 Additional Enhanced Features (Rev 12.5a, p42, 当 byte92 bit4=0)
# (起始地址, 长度, 名称)
ENHANCED_LAYOUT: list[tuple[int, int, str]] = [
    (56, 2, "增强控制通告 (Enhanced Controls Advertisement)"),
    (58, 2, "增强状态通告 (Enhanced Status Advertisement)"),
    (60, 6, "增强信号完整性控制通告 (Signal Integrity Adv.)"),
    (66, 1, "最大功率消耗 (Max Power, LSB=0.1W)"),
    (67, 1, "二级扩展规范合规码 (Secondary Ext Spec, SFF-8024 T4-4)"),
    (68, 3, "保留 (未来通告/状态)"),
    (71, 4, "增强控制寄存器 (Enhanced Control)"),
    (75, 20, "保留"),
]

# 实时诊断: (起始地址, 名称, 参数键) —— SFF-8472 Table 9-16 (Rev 12.5a, p46)
DIAG_FIELDS: list[tuple[int, str, str]] = [
    (96,  "温度 (Temperature)",        "temp"),
    (98,  "电压 (Vcc)",                 "voltage"),
    (100, "TX 偏置电流 (TX Bias)",      "bias"),
    (102, "TX 光功率 (TX Power)",       "tx_power"),
    (104, "RX 光功率 (RX Power)",       "rx_power"),
    (106, "激光温度 (Laser Temp, 可选)", "laser_temp"),
    (108, "TEC 电流 (TEC Current, 可选)", "tec"),
]

# 均衡/加重: SFF-8472 Table 9-18/9-19 (Rev 12.5a, p49)
EQ_NIBBLE_DESC: dict[int, str] = {
    0: "无 EQ", 1: "1 dB", 2: "2 dB", 3: "3 dB", 4: "4 dB", 5: "5 dB",
    6: "6 dB", 7: "7 dB", 8: "8 dB", 9: "9 dB", 10: "10 dB",
    11: "保留", 12: "保留", 13: "保留", 14: "保留", 15: "保留",
}
EMPH_NIBBLE_DESC: dict[int, str] = {
    0: "无加重", 1: "1 dB", 2: "2 dB", 3: "3 dB", 4: "4 dB", 5: "5 dB",
    6: "6 dB", 7: "7 dB",
    8: "厂商自定义", 9: "厂商自定义", 10: "厂商自定义", 11: "厂商自定义",
    12: "厂商自定义", 13: "厂商自定义", 14: "厂商自定义", 15: "厂商自定义",
}


# =========================================================================
# 辅助函数
# =========================================================================

def lookup(table: dict[int, str], code: int) -> str:
    """查码表; 未知/保留码返回 "未知/保留 (XXh)"。"""
    hit = table.get(code)
    if hit is not None:
        return f"{code:02X}h = {hit}"
    return f"未知/保留 ({code:02X}h)"


def lookup_plain(table: dict[int, str], code: int) -> str:
    """同 lookup 但不带 "XXh =" 前缀(用于需要纯含义的场合)。"""
    return table.get(code, f"未知/保留 ({code:02X}h)")


def decode_bits(value: int, bits: dict[int, str],
                reserved_mask: int | None = None) -> tuple[list[str], list[int]]:
    """解码一个字节的位域。

    返回 (置位位含义列表, 被置位的保留位号列表)。
    bits 键为位号, 值为含义; 含义以 "保留" 开头的位计入保留位列表。
    """
    names: list[str] = []
    reserved_set: list[int] = []
    for bit, desc in bits.items():
        if value & (1 << bit):
            names.append(f"bit{bit}: {desc}")
            if desc.startswith("保留"):
                reserved_set.append(bit)
    return names, reserved_set
