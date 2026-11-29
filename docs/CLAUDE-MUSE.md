# Claude 当导演 Muse 当执行：本地 Claude 直接给 Muse 派活

这是 [DaBinBinah/muse-bridge](https://github.com/DaBinBinah/muse-bridge) 的一个 fork。原项目把 muse.ai 网页包成 OpenAI 兼容接口，我们在它上面改了两处，加了一个派活脚本，让本地的 Claude Code 能自己开 Muse 对话派任务，同时开几个一起跑。

## 为什么要这个

我们的分工是 Claude 在 Mac 终端里当导演：写分镜、写提示词、本地剪辑。Muse 在云端当执行：出图、出视频、查资料。以前两边只能靠一个共享文件夹传话，Claude 写好任务，还得人去 Muse 那边说一句「去看」。现在 Claude 自己开对话把任务发过去，不用人在中间传话。

## 链路

```
Claude Code ──> tools/muse_send.py ──> MuseBridge（本机 127.0.0.1）
                                          │ 每个任务开一个 muse.ai 对话，同时跑
                                          v
                                    Muse（云端 agent）
                                          │ 用它自己的文件连接器
                                          v
                              写回 Mac 上的共享文件夹 / 结果直接由 MuseBridge 取回
```

- 纯出图、出视频：MuseBridge 直接把成品取回本机，`/v1/images/generations`、`/v1/videos`。
- 要 Muse 读写你电脑上的文件：Muse 那边得先接好一个文件连接器（我们用的是 [MuseLink](https://github.com/Aenvo/MuseLink)），而且任务要发到接了连接器的那个号上。

## 原理

muse.ai 没有官方 API。MuseBridge 在你电脑后台开一个看不见的 Chrome，替你操作 Muse 网页：

1. 你在它弹出的窗口里登录一次 Muse，它通过 Chrome 调试协议（CDP）读到登录 Cookie（包括网页脚本读不到的 HttpOnly 那几个），存在本机 `data/`。
2. 收到一个请求，它给这个号开一个标签页，打开 `muse.ai/thread/new` 新建对话，把任务填进输入框，点发送。
3. 它盯着页面：停止按钮消失、回复文字不再变化，就当回复结束，把文字取下来；有图片或视频附件就在页面里下载回来存到本地。
4. 对外提供 OpenAI 兼容接口（`/v1/chat/completions`、`/v1/images/generations`，另有 `/v1/videos`），任何会调 OpenAI 的程序改个地址就能用。
5. 一个号可以同时开几个标签页，每个标签页一个对话，所以一个号就能并发；多个号之间按策略分配。

## 我们改了什么

1. **把任务钉在指定的号上。** 请求里写 `"user": "acc:<账号 id 或备注名>"`，这个任务只走这个号，忙就排队，不会被分到别的号。为什么需要：只有接了文件连接器的那个号能写你的电脑，分到别的号上的任务会失败，或者更糟，说做完了其实没做。改动在 `src/muse2api/accounts/pool.py`，测试在 `tests/test_pool.py`。
2. **出图取原图。** muse.ai 从 2026-11-19 起聊天里只显示约 498px 的缩略图，原图要点开查看器才加载。现在出图会自动点开查看器取原图，实测 498×280 变成 2048×1152。做法来自 [czg86389-hub/muse2api](https://github.com/czg86389-hub/muse2api) v1.6.12（#62，MIT）。改动在 `src/muse2api/drivers/browser/driver.py`。
3. **派活脚本** `tools/muse_send.py`：一次发几个任务，每个任务一个对话，同时跑，只用 Python 标准库。
4. **Claude Code 技能** `claude/muse-dispatch/SKILL.md`：告诉 Claude 什么时候、怎么用上面这些。

## 怎么用

```bash
git clone https://github.com/kk43994/claude-muse-bridge.git
cd claude-muse-bridge
python3 -m venv .venv && .venv/bin/pip install -e .
cp .env.example .env
# 改 .env：MUSE2API_DRIVER=browser
#          MUSE2API_CHROMIUM_PATH=/Applications/Google Chrome.app/Contents/MacOS/Google Chrome（Mac）
#          MUSE2API_ACCOUNT_MAX_CONCURRENCY=3（一个号同时开几个对话）
.venv/bin/python -m muse2api            # 只监听 127.0.0.1:18610
```

登录：打开 <http://127.0.0.1:18610/dashboard> →「账号」→「浏览器登录」，在弹出的窗口里登你自己的 Muse 号。备注名写好认的，比如 `work`。

派活：

```bash
.venv/bin/python tools/muse_send.py --account work \
  "在共享文件夹写 a.md，内容是当前时间" \
  "在共享文件夹写 b.md，内容是当前时间"
```

想让 Claude Code 自己用：把 `claude/muse-dispatch` 放进你的技能目录（`~/.claude/skills/`）。

## 实测踩过的坑

- **Muse 说「完成」不等于完成。** 有一次它说写好了，文件其实写进了它自己云端机器的同名文件夹，电脑上什么都没有。验收只看结果本身（电脑上有没有这个文件、连接器日志里有没有这次写入），不看它的回复。
- **回复会提前回来。** Muse 经常先回一句「收到 这就写」然后继续干，接口这时已经返回了。活干没干完同样看结果。
- **新对话不一定认识你的连接器。** 连接器是跟号走的，号登错了，新对话会老实说找不到。先确认登的是接了连接器的那个号。
- **审批卡会被自动拒绝。** 原项目遇到 Muse 弹出「需要你批准」的卡片会自动点拒绝（防止结果被设成公开链接）。要是你的任务必须批准才能做，得自己改 `DENY_APPROVALS`。
- **一个号就能并发。** 同一个号开 3 个对话同时写文件，40 秒内都写完了。不用为了并发去开一堆号。

## 声明

这是第三方开源工具，跟 Meta、muse.ai、Anthropic 都没有关系。它靠自动操作网页运行，网页一改就可能失效，账号也有被限制的风险。只用你自己的号，遵守 Muse 的使用条款。登录信息只存在你本机的 `data/` 里，不要把服务开到公网。
