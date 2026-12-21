# Gerber → Altium Designer 19

从生产文件到可编辑 PCB、原理图及双向定位的分阶段恢复工作流。完整操作和验收步骤见 [SKILL.md](SKILL.md)。可以人工执行，也可以把本目录复制到 Codex 技能目录并调用 $gerber2ad-workflow。

Python 3.10+，仅用标准库。AD 回读需要 Windows 和 Altium Designer 19。工具提供取点、生成回读脚本和一致性核验。丝印识别、封装归属、建库与网络重建仍需根据各板的证据操作。仓库仅含模拟测试，真实工程和导出文件请放在仓库外。

## 1. 自检和取点

~~~powershell
python -m unittest -v
python workflow.py extract ../flashes.csv ../F_Cu.gbr ../B_Cu.gbr
~~~

支持 KiCad 风格绝对坐标 4.6、毫米、逐行显式 XY D03 和基础 TO 属性。每个闪光保留原层、光圈、坐标及可用的属性。缺失属性留空。区域、走线、步进重复、坐标变换和模态省略等不在取点范围内。仅用于候选清单，需与独立 CAM 查看器核对。已有可编辑 PCB 可跳过此步。

## 2. 建立独立的预期映射

按工作流复核封装和原理图。在工程目录保存 UTF-8 的 pins.csv。每个实体焊盘一行，编号按文本保存。

~~~csv
ref,pin,pad,net,pcb_pad
U1,1,A,VCC,1
U1,1,B,VCC,1
U1,,EP,GND,EP
U1,2,C,,2
~~~

ref 为位号，pin 为逻辑脚号，pad 为原始焊盘编号，pcb_pad 为最终 AD 编号，默认依次取 pin、pad。共用脚重复写入且网名必须一致。仅 PCB 存在的散热焊盘留空 pin。空 net 代表 PCB 无分配网络、SCH 空名或独立单脚。保留带正负号的原始网名，不用表格软件自动转换。

## 3. 在工程副本中回读

~~~powershell
python workflow.py prepare ../demo/demo.PrjPcb ../demo/demo.PcbDoc ../run01
~~~

使用不含 @ 的 ASCII 路径和新输出目录。打开对应 AD19 工程，保存副本，加载 run01/readback.PrjScr，运行 Main。脚本编译指定项目、打开目标 PCB，输出 compile.log 和 board.log。每次使用不同目录，避免旧日志混入。检查 Messages 中的编译诊断。脚本模板来自 AD19 实测版本，生成后请先在副本确认兼容性。

~~~powershell
python workflow.py audit ../demo/pins.csv ../run01/compile.log ../run01/board.log
~~~

核验逻辑脚、命名网络、多重焊盘数量、PCB 位号集合、非空封装及 PCB UID 唯一性。异常返回非零。仅支持全局唯一位号、单一逻辑脚记录与不含竖线的名称。日志按 UTF-8 或纯 ASCII 读取。未分配网络的实体焊盘未逐个导出。通过后仍须核对 SCH 与 PCB 的 UID 配对、实物脚序、铜连通、交叉探针及 ERC/DRC。

## 4. 断点记录

每阶段在本地 PROGRESS.md 追加日期、输入版本、已完成项、输出位置、验证结果、未解决问题和下一步。更换输入时保留旧目录。提交前检查 git diff --cached，避免包含板图、校正记录、日志和任何客户资料。
