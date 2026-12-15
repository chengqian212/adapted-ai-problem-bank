# Palmer Penguins 本地交付 v2

当前唯一维护版本：308训练、A17、B17（90%/5%/5%最大余数取整）；三组互不重叠，A/B独立MacroF1，无镜像字段。
先读方案确认记录.md、落地报告_v2.md和上线预填表_Palmer Penguins企鹅体形分类.md。教师标准题包含评分答案，不整体挂给选手；player ZIP排除教师材料。
用户授权公有GitHub，数据／答案公开，按历史练习使用；不添加成品开源许可证，不用原插画。
旧版不保留额外本地副本，由Git历史追溯。平台与组织待确认，尚未线上上传或验分。

## 原创封面

中英文赛事封面已补齐，均为1920×1080、16:9 PNG且各≤5 MB。文件位于palmer_penguins_task/fig/（从题包目录看为fig/），中文cover_zh_1920x1080.png，英文cover_en_1920x1080.png；提示词及检查记录同目录保存。未使用原作者插画。

## 本地安装与复跑入口

以下命令从交付根目录`delivery/v2`执行，而不是从`palmer_penguins_task/`子目录执行：

```sh
python -m pip install -r palmer_penguins_task/requirements.txt -r tools/requirements-test.txt
python tools/sop_audit.py
```

安装命令用于准备新的Python环境；现有环境已满足依赖时无需重复安装。模型依赖与Notebook运行工具的两个清单路径均已写全。SOP复核从实际发布ZIP读取输入与代码，自动使用临时目录复跑两份解的两种入口、仅训练集预览及评分测试；完成后删除临时输入副本，输出`验证记录/SOP复核结果.json`，默认不覆盖原始正式验证记录。

Baseline只挂训练集时可先运行读取数据和训练模型单元；最后的推理单元必须有`DATA_PATH`或本地`test/`，缺少A/B输入时会明确报错，不生成伪造提交。

## SOP逐项复核

补齐项、逐项结果与线上阶段记录见[SOP逐项复核报告](SOP逐项复核报告_Palmer%20Penguins企鹅体形分类.md)；可粘贴的[中英文上线基础配置文案](上线基础配置文案_Palmer%20Penguins企鹅体形分类.md)另存，不扩展SOP六项预填表。
