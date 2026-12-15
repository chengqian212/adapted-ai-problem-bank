# 原创赛事封面

本题已准备两份独立可上传的封面，均为1920×1080、16:9、PNG，文件各小于5 MB：

- [中文版：cover_zh_1920x1080.png](cover_zh_1920x1080.png)
- [英文版：cover_en_1920x1080.png](cover_en_1920x1080.png)

采用内置image_gen生成原创南极企鹅画面与文字；英文版在同一原创画面上本地化标题并调整间距。未提供或复用Allison Horst原作者插画、贴纸、测量图或第三方照片。

这是AI生成的课程封面，不是野外实拍或用于读数的精密测量图。仅作题目识别和赛事封面；正式输入、单位与评分以题面及CSV为准。中英文分别用于平台对应语言的基础配置封面上传，不要求题面正文重复嵌入。

image_gen原始输出为1672×941，按明确要求用tools/export_covers.ps1做等比缩放及居中比例校正，导出精确1920×1080；没有在工具外重画或更改语义内容。

最终提示词及生成方式见[cover_generation.json](cover_generation.json)，尺寸、字节数、源图和成品SHA256见[cover_validation.json](cover_validation.json)。未自行给成品添加开源许可证，沿用项目已有发布约定。
