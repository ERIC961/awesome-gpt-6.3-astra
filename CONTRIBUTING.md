# 贡献指南 · Contributing

[提交作品](https://github.com/ERIC961/awesome-gpt-6.3-astra/issues/new?template=submit-case.yml) · [更正信息](https://github.com/ERIC961/awesome-gpt-6.3-astra/issues/new?template=correction.yml) · [申请移除](https://github.com/ERIC961/awesome-gpt-6.3-astra/issues/new?template=removal.yml)

## 提交作品

请提供原作者或发布团队的 X 原帖、明确提到 GPT-6.3 Astra 的依据、作品类型和简短描述。只投稿一次。若有公开的演示、源码或提示词，请附原始出处。缺少翻译或开发环境时，直接发 Issue 即可。

## 修改数据

1. 编辑 [cases.json](cases.json)，参考 [字段定义](cases.schema.json)。每个帖子只有一条记录。新增或移除时同步更新 `total`。
2. `id` 使用 19 位字符串。账号不带 @，原帖链接使用 `https://x.com/账号/status/帖子ID`。`createdAtBeijing` 使用北京时间，格式为 `YYYY-MM-DD HH:MM CST`。时间可用下方命令计算。`isGrayTest` 为原帖早于 `releasePost`。
3. `summaryZh` 和 `summaryEn` 用自己的话描述。区分发布账号与实际创作者。标注费用、用时等自述来源。分类取自 schema。`tools` 和 `tags` 只填有依据的信息。`mediaType` 的历史值「无」表示没有记录媒体类型。
4. `addedAt` 是北京时间收录日期，存量数据取首次入库日期。`verifiedAt` 是直接核对原帖的日期，未核对用 null。两者使用 `YYYY-MM-DD`。互动数据为非负整数。未采集时，将 `likes`、`views`、`bookmarks` 和 `reposts` 一起设为 null，页面会隐藏计数。顶层 `metricsFetchedAtBeijing` 是默认采集时间，格式为 `YYYY-MM-DD HH:MM`（北京时间）。单独新增或更新时，在该条记录上填写同名字段，保留其他作品的采集时间。全量重新采集时更新顶层时间，移除不再适用的单条时间。
5. `demoUrl`、`sourceCodeUrl`、`prompt` 可省略。提供任一项时须附 `resourceSource` 公开出处。使用 HTTPS，禁止伪造提示词、附带访问凭据或推广参数。
6. 默认提交 `"preview": null, "previewRights": "none"`。有权使用图片时可添加 `media/帖子ID.jpg`，填写对应路径、`"previewRights": "permitted"` 和 `rightsSource` 公开依据。移除封面时删除对应文件并恢复默认值。授权范围见 [NOTICE](NOTICE.md)。

要在中英文 README 展示某件作品，请在该案例上添加 `featured`，填入不重复的正整数 `order` 和两个短标题 `titleZh`、`titleEn`。封面按序号从小到大两列排列，优先选择宽高比相近的图片。移除封面时同时移除 `featured`。

## 作品页与来源

- 作品使用 `titleZh`、`titleEn` 两个短标题。`slug` 可选，使用小写字母、数字和连字符，以字母开头。未设置时用帖子 ID。发布后请保持地址稳定。中文路径为 `cases/<slug>/`，英文为 `cases/<slug>/en.html`。
- `prompt` 保留有出处的原文。只有原帖线索时，填写 `promptSource` 和 `resourceSource`，不猜测原文。`practice.zh` 和 `practice.en` 是本站原创练习。提示词筛选包含原文或作者帖链接。
- `video` 可填写公开的 X 媒体地址 `url`、整数时长 `seconds`、来源 `source`，并设置 `mediaType` 为「视频」。请核对原作和展示权利，不上传第三方视频文件。
- 同题对比用 `comparison` 列出各项的 `model`、可选的 `minutes` 和 `usdCents`（美元分）。工具组合也可以单列。未知数字省略。另有参考资料时填写 `comparisonSource`。请说明输入、设置与测试条件的差异。

## 本地生成和检查

在仓库根目录使用 Python 3.10 或更新版本。生成器只依赖标准库。

```sh
python3 -c "from scripts.validate import posted; print(posted('2131466959531442389').strftime('%Y-%m-%d %H:%M CST'))"
python3 scripts/validate.py
python3 scripts/build.py
python3 scripts/build.py --check
python3 -m unittest discover -s tests -v
python3 -m http.server 3000 --bind 127.0.0.1
```

在浏览器访问端口 3000，检查两种语言、手机宽度、收藏、搜索和排序。已安装 Playwright 和 Chromium 时可另运行 `python3 tests/browser.py`。修改模板或网站资源后，请重新生成并提交画廊、两份 README、轨道图、`cases/` 中的双语作品页、`sitemap.xml` 和 `CHANGELOG.md`。请勿手改生成文件。分享卡原稿为 `templates/share.html`，如要更新请在 1200 × 630 视口下以 1 倍倍率截取为 `assets/share.png`。

仓库在 main 根目录使用 GitHub Pages，`.nojekyll` 允许直接发布生成文件。PR 检查离线运行，不访问投稿提供的外部地址。合并前请人工核对原帖、外链和图片权利，并确保检查通过。请勿提交密钥或个人隐私资料。

## 外链巡检

[Check public resources](https://github.com/ERIC961/awesome-gpt-6.3-astra/actions/workflows/links.yml) 在 main 的数据或巡检配置更新后及每周一运行，也可手动执行。每次运行摘要记录时间、帖子 ID 和结果。只对已审查的 main 使用 `python3 scripts/check_links.py`。新增资源域名需单独审查后写入 `.github/resource-hosts.txt`。检查不跟随跳转，不抓取 X 帖子，不改动数据。404 和 410 会使任务失败，访问限制、重定向和网络错误仅提示复查。

## English

Use the forms above for submissions, corrections and removals. Include a first-party X post explicitly crediting GPT-6.3 Astra. Check for duplicates. Identify the creator, explain the work in your own words and cite any public resources. Issues are welcome without translations.

For a PR, edit [cases.json](cases.json) using the [schema](cases.schema.json). Keep IDs as strings. Include both summaries, update the total, and use UTC+8 for dates. Set `addedAt` to the catalog date and leave `verifiedAt` null until you check the post directly. Derive `isGrayTest` from the post time relative to the release post. Supply a public `resourceSource` for any demo, code link or prompt. Use null for the preview and `none` for its rights status unless you can document permission. Read [NOTICE](NOTICE.md) before contributing.

The top-level `metricsFetchedAtBeijing` records the default snapshot time in `YYYY-MM-DD HH:MM` (UTC+8). When adding or refreshing individual posts, put the same field on each affected entry with its actual snapshot time. For a full refresh, update the default and remove obsolete overrides.

Leave all four interaction counts null if unavailable. Supply both project titles. Each language gets a page under `cases/<slug>/`, defaulting to the post ID. Keep published slugs stable. Use `promptSource` and `resourceSource` to link a prompt without quoting it. Keep original exercises in `practice`. Public X media references use `video.url`, integer `seconds` and `source`. Check rights first. The optional `comparison` array records models or tool combinations with minutes and integer USD cents when known. Cite additional evidence in `comparisonSource`.

A separate workflow checks reviewed resource hosts on main each Monday and after relevant changes. Review the timestamped job summary before acting on warnings. Never run the online checker on untrusted PRs.

Run the commands above with Python 3.10+ at the repository root. Commit generated outputs with their inputs. Optional browser tests use Playwright and Chromium. Review both languages and mobile layout. GitHub Pages serves the root of main after merge. Review source links and rights before publishing.

To feature a cover in both READMEs, add a `featured` object with a unique positive `order`, `titleZh` and `titleEn`. Remove that object if the cover is withdrawn.
