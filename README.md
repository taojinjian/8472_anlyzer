# SFF-8472 写码文件分析器

分析符合 **SFF-8472** 标准的光模块写码文件(EEPROM 镜像, 常见 `.bin`):按规范解码
A0h(Serial ID)与 A2h(诊断)两页存储映射的每一个字段,并验证校验和。

解码依据(见 `Doc/` 目录):

- **SFF-8472 Rev 12.5a** — Management Interface for SFP+(存储映射、字段编码、校验和规则)
- **SFF-8024 Rev 4.13** — Module Management Reference Code Tables(代码值字典)

## 功能

- **自动识别文件布局**:128 字节(A0h 低半页, 最常见)/ 256 字节(完整 A0h 页)/
  512 字节(A0h + A2h 诊断页),非标准大小给出警告后就近解析
- **全字段解码**:标识符/连接器/编码/合规码/速率(含 byte12=FFh 高速率路径)/
  链路长度(含线缆与光模块双义字段)/厂商信息/波长/选项位/诊断类型/门限/
  实时诊断(内部或外部校准换算, 功率同时给 mW 与 dBm)/告警警告标志等
- **校验和验证**:CC_BASE / CC_EXT / CC_DMI(GUI 中以绿/红徽章显示)
- **异常提示**:对真实厂商文件中的不规范编码(疑似误填、保留位置位、双义字段、
  布局歧义)按规范如实解码,并在提示中给出备选解读,**绝不静默纠正**
- **输出**:GUI 内查看 + 导出 UTF-8 文本报告(TXT)与机器可读 JSON

## 使用

### 图形界面(推荐)

```
启动分析器.bat        # 或: pythonw gui_app.py
```

操作:打开文件 → 三个页签(字段解码 / 文本报告 / HEX 数据)→ 保存 TXT / JSON。
双击字段行可把解码内容复制到剪贴板。

### 命令行

```
python cli.py <写码文件>                       # 终端打印报告
python cli.py <写码文件> --txt 报告.txt         # 保存文本报告
python cli.py <写码文件> --json 数据.json       # 保存 JSON
python cli.py <写码文件> -q --txt a.txt --json a.json   # 静默导出
```

### 作为库

```python
from sff8472 import parse_file, build_report, to_json

result = parse_file("bin/25G-AOC-5-Juniper.bin")
print(build_report(result))
data = to_json(result)          # JSON 字符串
```

## 目录结构

```
sff8472/           核心解析库(零依赖, 可独立使用)
  model.py           数据模型 (Field / ChecksumResult / ParseResult)
  code_tables.py     全部 SFF-8024/8472 代码表(升级规范只改此文件)
  parser.py          布局识别 + A0h/A2h 解码 + 歧义决策
  checksums.py       CC_BASE / CC_EXT / CC_DMI
  calib.py           诊断换算(内部量纲 + 外部校准公式/多项式)
  report.py          中文文本报告(CJK 宽度对齐)
  json_export.py     JSON 导出
  hexdump.py         HEX 转储
gui_app.py         tkinter 图形界面
cli.py             命令行入口
tests/             单元测试(python -m unittest discover -s tests)
bin/               示例写码文件(25G SFP28 AOC 5m, Juniper 740-084666)
out/               示例输出(TXT/JSON, 可删除, 由 CLI 重新生成)
tools/             开发辅助(PDF 文本提取, 与分析功能无关)
```

## 测试

```
python -X utf8 -m unittest discover -s tests -v
```

43 项测试覆盖:样例文件逐字段期望值、校验和(含篡改反例)、256B/512B 布局、
内部/外部校准换算、Rx 多项式、边界大小(40B/129B/513B)、布局歧义探测。

## 解码口径说明(真实文件常见的不规范点)

| 现象 | 本工具的处理 |
|---|---|
| 字节 2 连接器码与产品物理形态不符(如样例 AOC 填 0Bh 光尾纤, 通常应为 07h LC) | 照实解码 + 提示"疑似误填" |
| 线缆类模块在字节 60-61 填波长(如 03 52h = 850 nm) | 按 Table 8-2 线缆规格位解码, 并提示保留位置位与备选波长解读 |
| 字节 18/19 光学长度与线缆长度双义 | 按线缆/光模块判定分流, note 给出另一解读 |
| CC_DMI 失配 | 降级为警告:规范定义为启动时快照, 写码文件可能合法失配 |
| 字节 92 bit5/bit4 校准位异常(同时置位/均未置位) | 给出警告并按外部/内部校准解读 |
| 大于 512 字节(厂商多页) | 警告后仅解析前 512 字节 |

本工具为**只读分析工具**,不修改写码文件内容。
