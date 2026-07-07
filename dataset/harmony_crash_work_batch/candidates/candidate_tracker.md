# Harmony Crash Batch3 Candidate Tracker

目标：总计 100 个样本，已完成 10 个，还需新增 90 个。

难度分布目标：`simple`、`medium`、`hard`、`very-hard` 四档尽量均衡。批量阶段可优先完成低风险样本，但 tracker 必须持续保留 hard / very-hard 候选，避免最终数据集过度集中在简单路径。

当前 accepted 严格触发难度分布：`simple=3`、`medium=6`、`hard=0`、`very-hard=0`，另有 batch2 历史启动类例外 1 个只计入总数，不参与后续难度均衡。后续新增优先推进可脚本化的 hard / very-hard 候选；simple / medium 只在证据强、产物可快速 3/3 验收时少量补充，并继续保留 hard / very-hard 的阻塞原因和下一步。

稳定性验收：每个入集样本的 `script.py`、`check.py`、`check_fixed.py` 默认重复 3 轮。3 轮 buggy 稳定复现且 fixed 3 轮同路径无新增目标签名 crash，metadata/README 标记 `quality: very_good`；未达到 3 轮稳定的候选不能标记 very good。

均衡执行策略：每 4 个新增 accepted 尽量覆盖 `simple`、`medium`、`hard`、`very-hard` 各 1 个；如果某档因当前 emulator/API/ABI/系统能力不可验收，必须记录 blocker 和下一步，再用相邻档位的高质量样本临时补位。触发难度只看业务触发路径，不看 HAP 运行、安装、构建、mock、seed 或 SDK 获取难度。

状态枚举：

- `accepted`：已入集并通过 buggy/fixed 自动验证。
- `ready-to-verify`：HAP 或源码边界明确，下一步可安装验证。
- `building`：正在构建或做最小适配。
- `needs-seed/mock`：目标明确，但需要前置状态。
- `close-to-repro`：已到达部分业务链路或目标前置，但尚未稳定命中目标签名；保留复现材料和下一步。
- `blocked-recorded`：暂不可验收，但原因和下一步已记录。
- `rejected`：不满足真实 App、修复证据、目标 crash 或验收规则。

触发难度：

- `simple`：1 到 3 个 UI 操作，前置为空或一次性 seed，无退出重进、长按、多轮等待或设备配合。
- `medium`：4 到 8 个操作，需要一次导入/设置/页面切换/mock 响应或短等待，仍可稳定脚本化。
- `hard`：多页面往返、退出重进、长按/滑动组合、两次以上触发、长等待、真实服务状态或系统设置配合。
- `very-hard`：特殊硬件、蓝牙/键鼠、热点/VPN、输入法启用、真机交互、系统组件配合、长时间运行、随机时序或多设备协作。

业务前置条件本身参与触发难度；制造前置条件的工程成本另记为验证风险。验证风险不参与触发难度，例如：无 release HAP、源码构建复杂、SDK/API 不匹配、私有 sandbox seed、缺系统组件、mock 服务复杂、签名缺失等。

判定时先列触发动作清单，再评级。动作清单只写用户或 `script.py` 实际执行的业务动作；HAP 是否好运行、源码是否好构建、SDK 是否匹配、mock/seed 是否难写，只进入验证风险。

判级流程：先排除启动即崩；再列业务触发动作；再列必要业务前置；最后把 HAP/构建/SDK/mock/seed/签名等工程成本移到验证风险。难度只按触发路径本身判断，包括步数、前置条件、设备/系统配合、二次触发、长按、退出重进和等待时长。

最终口径：越难触发的 bug 才定义为越难；HAP 是否难运行、难安装或难构建不参与触发难度。

新增排除规则：

- 后续新增样本不收“打开 App 就闪退 / 启动即崩”这类低级 bug。
- 必须有明确业务触发路径。触发可以短，但不能只是安装后打开。
- 启动崩如果来自系统环境、缺 HSP、缺 native 组件或初始化依赖失败，直接 `rejected` 或 `blocked-recorded`。
- 之前 batch2 已验收的 6 个仍按用户目标计入总数；新候选执行本规则。

| # | App / Repo | Stars | 类型 | 证据 | Buggy / Fixed | 触发难度 | 验证风险 | 状态 | 阻塞 / 下一步 |
| --- | --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | Aigis | TBD | 2FA | batch2 accepted | v0.2.1 / v0.2.2 | medium | seed OTP 前置 | accepted | 已计入 |
| 2 | PicACG_Next | TBD | 漫画 | batch2 accepted | parent / fix commit | simple | 源码构建/unsigned HAP | accepted | 已计入 |
| 3 | Harmonic | TBD | 音乐 | batch2 accepted | 3c027635 / 006c099 | medium | Subsonic mock | accepted | 已计入 |
| 4 | CloudMusic-HarmonyOSNext | TBD | 音乐 | batch2 accepted | v1.3.8.1 / v1.4.0 | medium | API mock/preference seed | accepted | 已计入 |
| 5 | ohtotptoken | TBD | 2FA | batch2 accepted | issue66 boundary | medium | 需制造异常 OTP URI；源码构建 | accepted | 已计入 |
| 6 | Easy-Slimming | TBD | 健康 | batch2 accepted | 34c9a64 / 4676d4b | simple | build-only patch；注意后续新增不再收打开即崩 | accepted | 已计入 |
| 7 | awaLiny2333/LinysBrowser_NEXT | 272 | 浏览器 | issue #76 closed | parent a4d6f153 / a4d6f153 boundary HAP | medium | release HAP 可装；ArkWeb 下载委托和“未启动任务”时序仍未稳定制造 | close-to-repro | 已验证 API20 上可启动、可打开本地下载 fixture，server 能收到 `/download.html` 请求，但下载面板未形成任务卡片，未产生 `The download task is not started yet` 目标签名；后续需源码/sandbox seed 直接制造未启动下载任务 |
| 8 | awaLiny2333/LinysBrowser_NEXT | 272 | 浏览器 | issue #61 closed + commit 5bf51ff | parent c1d9a9c / 5bf51ff boundary HAP | medium | HAP + 外部 seed URL + ArkWeb 拖放入口；API20 上同名 copy 未触发 File exists | close-to-repro | 已验证本地 seed 两次真实 drop 均命中 `drop_to_scratching_board`，hilog 显示同一 `same-name.svg` copy 到同一 sandbox 路径，但 API20 上未产生 `File exists`/jscrash。后续试原始超长文件名/网页或源码 drop seed |
| 9 | awaLiny2333/LinysBrowser_NEXT | 272 | 浏览器 | issue #94 closed + v2.0.0-beta 过大 webstate 降级逻辑 | v1.8.1-beta / v2.0.0-beta | hard | 需 sandbox seed `files/continues/*` 和 `start_up_option=continue`；buggy HAP 可装 API20，fixed HAP min API23 当前设备不可验；ArkWeb restoreWebState 行为有随机性 | blocked-recorded | 候选适合但本轮停止推进。已下载 `downloads/linys_issue94/LinysBrowser-issue94-buggy-v1.8.1-beta.hap` 和 `LinysBrowser-issue94-fixed-v2.0.0-beta-HMOS.hap`；buggy 在 API20 安装成功后已卸载，fixed module.json 显示 `minAPIVersion=60100023`。最短后续路径：API23 emulator/真机 + seed >512KB webstate，验证 buggy restore 崩、fixed 跳过 webstate 并 load `_url` |
| 10 | FooIbar/EhViewer | 4400 | 图库/阅读 | issue #113 + PR #141 | 1.8.11 snapshot / PR merge | medium | Android-on-HarmonyOS 兼容类，不是 NEXT 原生；需断网 | blocked-recorded | 断网后点击进入首页崩溃，非启动即崩；是否纳入需确认数据集是否接受 Android/HarmonyOS4 |
| 11 | FCL-Team/FoldCraftLauncher | 4100 | 游戏启动器 | issue #823 closed | 1.2.0.2 / later fixed TBD | hard | 多指手势设备；HarmonyOS4/Android兼容类 | blocked-recorded | 主界面皮肤预览三指以上缩放松手崩溃，非启动即崩 |
| 12 | DeeChael/Esjzone | 26 | 小说/阅读 | issue #12 closed | issue version / later fixed TBD | medium | stars 低；可能需要登录/收藏记录 | blocked-recorded | 点击收藏或历史记录进入详情/章节业务页崩溃 |
| 13 | xiaobaigroup/ClashBox | 3781 | 代理工具 | issue #18 closed | issue version / later fixed TBD | hard | 步骤和日志不精确，需配置/VPN状态 | blocked-recorded | 使用中导入配置、开启代理、切换节点/前后台循环候选 |
| 14 | siyuan-note/siyuan-harmony | 53 | 笔记 | issue #17043 | 3.5.7 / 3.5.8 | n/a | 启动/升级崩，不符合 batch3 新规则 | rejected | 排除：升级后打开即崩，后续只挖非启动业务路径 |
| 15 | mgz0227/legado-Harmony | 2029 | 阅读 | release V1.0.1.5 | <= V1.0.1.4 / V1.0.1.5 | hard | 当前 API20 emulator 缺 ReaderKit HSP，启动期 cppcrash；需带 `com.huawei.hmsapp.readerkit/kitview.hsp` 的环境 | blocked-recorded | 打开阅读页、启用音量键翻页、退出阅读页后按系统音量键触发；含退出和系统键配合，release note 明确修复 |
| 16 | mgz0227/legado-Harmony | 2029 | 阅读 | release V1.0.1.6 | V1.0.1.5 / V1.0.1.6 | medium | 当前 API20 emulator 缺 ReaderKit HSP，启动期 cppcrash；需带 ReaderKit 的环境 | blocked-recorded | 进入阅读/主题相关状态后日间/夜间模式互相切换闪退；release note 明确修复 |
| 17 | mgz0227/legado-Harmony | 2029 | 阅读 | release V1.0.1.4 | <= V1.0.1.3 / V1.0.1.4 | medium | 当前 API20 emulator 缺 ReaderKit HSP，启动期 cppcrash；需带 ReaderKit 的环境和带背景主题 seed | blocked-recorded | 主题管理中编辑带背景的主题闪退；release note 明确修复 |
| 18 | mgz0227/legado-Harmony | 2029 | 阅读 | PR #268 merged | pre-c3e1647 / c3e1647 或后续 release | medium | 需源码构建 buggy 或找前置 HAP；需制造大量搜索结果 seed | blocked-recorded | 进入书源搜索并产生大量结果后触发堆栈闪退；业务前置状态计入触发难度，PR 证据强但 buggy HAP 边界需补 |
| 19 | mgz0227/legado-Harmony | 2029 | 阅读 | PR #249/#250 merged | pre-5891856/pre-1a9522c / merged | medium | 需书籍和分组 seed；buggy 侧可能需源码构建 | blocked-recorded | 分组管理页面预览书籍闪退；两个 PR 归为一个候选，不拆样本 |
| 20 | mgz0227/legado-Harmony | 2029 | 阅读 | PR #248 merged | pre-2021944 / 2021944 | simple | 需订阅源输入 seed；buggy 侧可能需源码构建 | blocked-recorded | 订阅源页面新增订阅源闪退；优先级低于 release-HAP 候选 |
| 21 | SolidFaker/ohtotptoken | 122 | 2FA | commit 7181501 | e82747e / 7181501 | medium | commit-only；MMKV seed；unsigned HAP；坐标脚本 | accepted | `quality=very_good`。已入集：`dataset/ohtotptoken-json-method-no-callable-click-edit`。启动后停在令牌页，滑动 TOTP 条目并点击编辑触发 `undefined is not callable`；2026-06-09 严格验收 buggy 3/3、fixed 3/3 通过 |
| 22 | Gokr-ble/LocalSendLite_HarmonyOS_NEXT | 21 | 文件传输 | release 0.1.0 + commit a9c3862 | 0.0.9 / 0.1.0 | very-hard | 依赖热点/`0.0.0.0` 网络状态；源码环境 seed 构建超时；release HAP 可装但当前 emulator 难制造热点网关 | blocked-recorded | 扫描 `192.168.43.1` 时自注册/渲染设备列表崩溃候选。source pair 已复制到 builds，`harmony describe` 成功但 `harmony compile .` 420 秒超时无 HAP；后续用真机热点或修 hvigor 构建 |
| 23 | azhu003/localsend-harmony | 77 | 文件传输 | issue #3 closed | unknown | n/a | 启动即崩/缺 rdbplus 依赖 | rejected | 排除：安装后打开即闪退，属于环境/依赖类 |
| 24 | harmoninux/HiSH | 555 | Linux Shell | issues #57/#58/#139/#3 | unknown | n/a | 启动/编译/签名兼容类，缺稳定修复边界 | rejected | 排除：打开后 2-3 秒闪退或 release 启动闪退，非业务路径 |
| 25 | shanyan-wcx/Harmshelf | 36 | 有声书 / Audiobookshelf 客户端 | release v2.2.1 + commit fe49721 | v2.2.0 / v2.2.1 | medium | local Audiobookshelf mock；deterministic login seed；unsigned PackageHap；seed 不改 `Play.ets` 目标逻辑 | accepted | `quality=very_good`。已入集：`dataset/harmshelf-close-player-undefined-libraryitemid`。打开书籍、播放、打开播放器、右上菜单、点关闭播放器触发 `Cannot read property libraryItemId of undefined`；2026-06-09 严格验收 buggy 3/3、fixed 3/3 通过 |
| 36 | shanyan-wcx/Harmshelf | 36 | 有声书 / Audiobookshelf 客户端 | release v2.0.3 + commit a014509 | v2.0.2 / v2.0.3 | simple | local Audiobookshelf mock；deterministic login seed；unsigned PackageHap；seed 不改 `LibraryItemDetail.ets` 目标逻辑 | accepted | `quality=very_good`。已入集：`dataset/harmshelf-empty-description-detail-replace`。启动后打开 mock 书籍详情页，详情 payload 的 `description: null` 触发 `Cannot read property replace of null`；2026-06-09 严格验收 buggy 3/3、fixed 3/3 通过 |
| 26 | shanyan-wcx/Harmshelf | 36 | 有声书 / Audiobookshelf 客户端 | commit 82b8c48 + release v2.2.5 | v2.2.4 / 82b8c48 或 v2.2.5 | medium | local Audiobookshelf mock；timing/race trigger；已构建 seeded HAP pair | close-to-repro | 已尝试播放后快速点 pause/seek/slider，多轮未产生新 Harmshelf faultlogger；保留 HAP 和日志，后续可改用更慢音频/错误音频或 AVSession 控制触发 |
| 27 | DaLongZhuaZi/manxia | 41 | 漫画 / 小说聚合 | commit 143ce68 + release v0.0.7-1032027 | v0.0.7-1031027 / v0.0.7-1032027 | medium | 需多书源 seed；当前 API20 emulator 缺 ReaderKit `com.huawei.hmsapp.readerkit/kitview.hsp`，同仓库 v0.0.6 已在跳过引导后 cppcrash | blocked-recorded | 多书源开启后进入全局搜索并执行搜索触发闪退；后续需带 ReaderKit 的系统镜像/真机，或做 buggy/fixed 等价的 build-only ReaderKit 移除/替代 patch 后再验 |
| 28 | likuai2010/ClashMeta | 1100 | 代理工具 | release v1.5.6 | 1.5.4 / 1.5.6 | hard | release signed HAP pair 已下载；需大节点/规则组 seed；当前 API20 非 root 镜像不能直接写 app DB，URL 导入无 TCP 请求，文件导入能复制 config 但 native 校验/落库卡住 | close-to-repro | HAP 可启动，非启动崩；已生成 420 节点 `big-rules.yaml`。文件 picker 可见并选择 `/Download/big-rules.yaml`，App 已复制到私有 `import/<uuid>/config.yaml` 且大小一致，但 `Profiles` 为空并停在“下载配置中”，不能到达启动代理/打开 `HugeGroup`。后续需 root/debuggable 镜像 seed RDB，或源码 patch 仅绕过导入校验 |
| 29 | xiaobaigroup/ClashBox | 3781 | 代理工具 | release 1.4.5/1.4.7 note | <= 1.4.4 / 1.4.5 或 1.4.7 | medium | 修复边界和触发配置较弱；需崩溃配置 seed | blocked-recorded | 配置管理/切换配置崩溃候选；优先级低于 ClashMeta，因为证据只写“配置崩溃” |
| 30 | openharmony/applications_photos | 1 | 系统图库 | commit f13a23c | parent 9d7aecc / f13a23c | simple | 系统 App 形态；需 OpenHarmony Photos HAP 和图库媒体数据 | blocked-recorded | 浏览图片后删除当前图片触发；适合系统 App 样本，但和第三方真实 App 数据形态不同 |
| 31 | xiaobaigroup/ClashBox | 3781 | 代理工具 | release 1.3.0 | 1.2.7 / 1.3.0 | medium | release HAP pair 已下载，API12/14 可装；需有效配置 seed、VPN 权限、native core 和 Go-JS IPC 触发点 | close-to-repro | 已启动 buggy，非启动崩；URL 导入 `big-rules.yaml` 后仍显示“暂无配置”，无 `org.xbgroup.clashnext` faultlogger。后续改用文件导入或 sandbox 配置 seed，再启动 core/刷新状态 |
| 32 | awaLiny2333/Dictionareow | 9 | 词典 / 工具 | commit 0d5b95c | 0.1.1 / 0.1.2 | simple | stars 低；release HAP compatible API22，采用两侧相同 API20 build-only 兼容 patch 重新构建 unsigned HAP；无外部服务/seed | accepted | `quality=very_good`。已入集：`dataset/dictionareow-default-dict-info-crash`。启动后点击底部 Info 入口触发 `Cannot read property mdx of undefined`；2026-06-09 严格验收 buggy 3/3、fixed 3/3 通过 |
| 37 | shanyan-wcx/Harmshelf | 36 | 有声书 / Audiobookshelf 客户端 | release v0.1.2 / commit 037c6e0 候选 | 0.1.1 / 0.1.2 | medium | local Audiobookshelf mock；single-file 无章节路径；已构建 buggy/fixed HAP pair | close-to-repro | 若 mock 缺省 `play_item.chapters`，buggy 能 3/3 触发 `Cannot read property length of undefined` at `Play.ets:1059`，但 fixed 0.1.2 同路径仍 3/3 崩；若 `chapters: []`，buggy 不崩。说明 `037c6e0` 未修该路径，不能入集，保留为后续更难 case 的反例材料 |
| 35 | DaLongZhuaZi/manxia | 41 | 漫画 / 小说聚合 | commit a81506e + v0.0.6 release line | v0.0.6-1014027 / v0.0.6-1019027 | simple | release HAP pair 已下载，compatible API18/target API19；当前 API20 emulator 缺 ReaderKit `com.huawei.hmsapp.readerkit/kitview.hsp`，buggy/fixed 均在跳过引导后 cppcrash，无法到达存储管理页 | blocked-recorded | 存储管理页无限循环导致 app crash，业务路径短且不属于启动即崩；已保留 HAP 和 cppcrash 日志。后续需带 ReaderKit 的系统镜像/真机，或等价 build-only patch 移除 ReaderKit 页面依赖后再做 buggy/fixed 验证 |
| 33 | OHPG/FinVideo | 52 | 媒体 / Jellyfin/Emby/Plex 客户端 | commit e4a397b `修复分页崩溃` | parent b349afe / e4a397b；release v0.3.2/v0.3.3 仅作 smoke 参考 | hard | 目标 fix 边界无 release HAP，需要源码构建；release `.app` 内 `entry-default.hap` 带 arm64 native 播放库，当前 x86 API20 安装失败；需 Jellyfin/Emby/Plex 最小 mock | blocked-recorded | 已下载 `downloads/finvideo_v032_v033/FinVideo-v0.3.2-publish-signed.zip` 与 `FinVideo-v0.3.3-publish-signed.zip` 并抽出 HAP；v0.3.2 安装返回 `install parse native so failed`。触发路径：登录 mock 服务 -> 进入分页设置 -> 切换 page size -> 重进媒体列表/设置读取非法偏好。适合后续 arm64 或源码 x86 构建 |
| 34 | iHongRen/SandboxFinder | 47 | 文件浏览器 | commit b4bcfa0 | 1.0.2 / 1.0.3 | medium | 无 HAP asset；需源码构建；文件路径异常面较宽，证据不是 issue 级 crash | blocked-recorded | 浏览/读写/复制/删除特殊 sandbox 路径时异常；适合作为文件操作类后续候选 |
| 38 | shanyan-wcx/Harmshelf | 36 | 有声书 / Audiobookshelf 客户端 | commit 01f5704 | e106283 / 01f5704 | medium | local Audiobookshelf mock；buggy/fixed HAP pair 已构建；当前 API20 能观察到旧状态残留但无 faultlogger | close-to-repro | 切换媒体库修复证据强。实测大库 -> 小库、系列页/作者页切库、空小库 payload 均不产生 `jscrash-com.audiobookshelf.shanyan`；旧版会在小库标题下残留 `Large Series` / `Large Author 1/2`，但没有稳定 crash。保留为后续真实服务或更极端 payload 候选 |
| 39 | OpenBMB/MiniCPM-V-Apps | 298 | 离线多模态 LLM | commit d43ded75 + harmonyos-v1.2 release | harmonyos-v1.1 / harmonyos-v1.2 | medium | HAP asset 线索明确；需要模型资源、选图和性能窗口；可能是 THREAD_BLOCK/appfreeze 而非 jscrash | ready-to-triage | 调高 `image_max_slice_nums > 1` 后选图，旧版 JS 线程执行 ViT prefill 触发卡死/闪退；新领域候选，下一步下载 v1.1/v1.2 HAP 并确认 API20 可装 |
| 40 | qinshah/PiliPlus | 190 | B 站第三方客户端 | release 1.1.5+1-ohos-6 + commit 40959f0 | 1.1.5+1-ohos-5 / 1.1.5+1-ohos-6 | simple | release signed HAP 公开可下载但 arm64-v8a only；当前 x86 emulator 不适合；公共图片入口依赖 B 站网络，登录页二维码保存入口可能最稳 | blocked-recorded | 不继续推进。证据强：release note 写“修复保存图片时的潜在空指针异常”，commit 增加 OHOS 相册权限请求。最短后续路径：arm64 OHOS 设备安装 old/new HAP，进入登录页点击“保存至相册”，验证旧版首次无权限路径是否 crash、fixed 是否仅弹权限或 toast |
| 41 | ErBWs/Kazumi | 257 | 番剧 / 视频播放 | commit b95a059 + release 2.1.4 | 2.1.3 / 2.1.4 | medium | release HAP 已下载但当前 x86 phone emulator 安装失败：native ABI 不匹配；目标修复主要是 OHOS desktop/2in1 分支，需要 arm64/2in1 环境或源码 x86 构建 | blocked-recorded | `b95a059` 明确为 `fix: handleScreenshot causes a client crash (#2150)`，2.1.4 release 写“修复截图问题”；当前环境不能进入播放器截图 3 轮验收，保留 HAP/source/metadata |
| 42 | dgh1818/immich_ohos | 77 | 相册 / Immich 客户端 | v1.141.1-ohos-v2.0.0 release | v1.9.0 / v2.0.0 | hard | HAP asset 线索明确，compatible API20/target API23；需要 Immich mock/服务端、媒体库、本机媒体状态 | ready-to-triage | 登录 Immich 后进入 Beta 时间线和“在此设备”页面；release 明确写崩溃修复。适合补 hard 分布，但服务端 seed 成本高 |
| 43 | wly5556/S1-Orange | 34 | 论坛客户端 | commit 4b7a5db | 82a62e6 / 4b7a5db | medium | 已构建 x86 mock HAP pair；当前 API20 runtime 已支持 `Scroller.getItemIndex`，page 1 -> 2 不崩；远端 API13 phone_x86 可见但 `harmony sdk install` 无法解析下载 URL | close-to-repro | 正确修复边界为 parent `82a62e6` -> fix `4b7a5db`，非 v1.2.5/v1.2.6。已用本地 mock forum 打开帖子 `2244111` 并横向翻页到第 2 页，无 S1 faultlogger；需要 API13 或等价旧运行时再验 |
