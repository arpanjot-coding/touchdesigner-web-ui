# TouchDesigner Web UI

[English 和其他语言](../../README.md)

在 TouchDesigner 中为自助终端、装置和交互屏幕制作 HTML 界面。用 HTML、CSS 和 JSON 编写页面。引导扩展自动构建网络，Web Render TOP 显示页面，本地 WebSocket 负责传递按钮事件和参数更新。

## 快速开始

1. 克隆或下载仓库，并保留原有目录结构。
2. 在 TouchDesigner 中打开 [TouchDesigner-Web-UI.toe](../../TouchDesigner-Web-UI.toe)，找到引导 COMP。若要集成到已有项目，请参阅[设置指南](../../SETUP_GUIDE.md)。
3. 在 **Settings → Project Path** 中填入包含 `core/`、`pages/` 和 `td_python/` 的仓库目录。路径请使用正斜杠 `/`。
4. 点击 **Build**，在 `transitions_out` 中查看输出画面。要测试按钮，请在包含界面的 Container COMP 上启用 **Viewer Active**，然后在其查看器内点击。

[操作指南（英文）](../OPERATING_GUIDE.md) · [仪表板教程（英文）](../DASHBOARD_GUIDE.md) · [TD WebUI Designer](../VISUAL_BUILDER_GUIDE.md)

示例依次经过 `start_page`、`page_one` 和 `end_page`。集成需要支持 Web Render TOP 和 Web Server DAT 的 TouchDesigner。默认配置无需 API 密钥。

## 自定义项目

通过 `pages/<name>/index.html` 及对应 CSS 修改布局，通过 `content.json` 修改文本、位置和翻译，通过 `core/master.json` 修改主题和共享设置。HTML 中的 `data-td-id` 值应与 `content.json` 中的键一致。可复用组件位于 `core/components/`，扩展位于 `td_python/`。

如需添加页面，请创建包含 `index.html` 和 `content.json` 的文件夹，再点击 **Rebuild**。请先保存项目，并将自定义内容保留在自动生成的算子之外，因为 **Rebuild** 会替换这些算子。导航、特效、翻译和数据分析的说明请参阅[开发指南](../../DEVELOPER_GUIDE.md)。

## 在浏览器中预览

安装 Python 3 后，在仓库根目录运行以下命令。

```sh
python -m http.server 8000 --bind 127.0.0.1
```

打开 `http://127.0.0.1:8000/pages/start_page/` 预览 HTML 和 JSON。请在 TouchDesigner 中测试导航、转场、参数同步和 CSV 数据分析。WebSocket 用于同一台计算机上的连接。

## 反馈与许可

在 [GitHub 上提交问题](https://github.com/arpanjot-coding/touchdesigner-web-ui/issues)时，请注明 TouchDesigner 构建版本、操作系统和复现步骤。

随附的 [Inter](../../assets/fonts/Inter-OFL.txt) 和 [Orbitron](../../assets/fonts/Orbitron-OFL.txt) 字体按 SIL Open Font License 1.1 分发。项目代码目前没有统一许可证。
