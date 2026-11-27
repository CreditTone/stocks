# FRED当前观测值

`fred_economic_observation_current`解析FRED观测值，由Python处理器直接更新六张宏观业务表：利率、通胀、就业、经济活动、金融条件、货币信贷。

同比、环比、利差倒挂和信用利差在写入时计算。相同日期按主键幂等更新，不保存FRED原始观测表，不运行SQL清洗文件。
