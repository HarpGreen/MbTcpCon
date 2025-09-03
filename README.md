# mbtcpcon
## 收包
socket向10351端口发字符串，用逗号","隔开

'{int slave_id},{int datatype},{int regstart},{int[values]}'

slave_id 从1开始
datatype 0：单寄存器 1：多寄存器
regstart 从0开始一般是0
数据统一int，小数要提前放大成整数发