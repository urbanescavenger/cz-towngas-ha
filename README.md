# 常州港华燃气 Home Assistant 集成

非官方 Home Assistant 自定义集成，把常州市区「常州港华燃气」微信公众号（常州港华安燃家）里的用气数据接进 HA。

> 不是港华官方项目，接口来自公开 H5 前端，随时可能失效；仅供个人查询自己的户号，不支持缴费/开户等写操作。

## 功能

只读，默认每 6 小时刷新一次（可在集成选项里改）。

| 实体 | 说明 |
|---|---|
| 燃气表读数 | 最新抄见读数，`gas` + `total_increasing`，可直接用于能源面板 |
| 本期用气量 | 最近一期账单的用气量 |
| 本期气费 | 最近一期账单金额（属性含账期、缴费状态、近 4 期历史） |
| 账户余额 | 预存余额（属性含下次预存、应缴、滞纳金） |
| 欠费金额 | 当前欠费 |
| 今日用气量 | 智能表当日用量；当日读数未上报时为未知 |
| 昨日用气量 | 昨日用量 |
| 本月用气量 | 当月每日用量合计 |
| 年度累计用气量 | 当年累计用气量 |
| 当前阶梯 | 当前阶梯名称（属性含年累计、各阶梯价格/用量） |

## 安装

### 方式一：Marketplace / HACS 自定义仓库（推荐）

1. 打开 Home Assistant 的 Marketplace（或 HACS）；
2. 添加自定义仓库：`https://github.com/urbanescavenger/cz-towngas-ha`，类别选「集成」；
3. 搜索「常州港华燃气」安装，重启 Home Assistant。

### 方式二：手动安装

把 `custom_components/cz_towngas` 整个目录复制到 HA 配置目录的 `custom_components/` 下，重启 Home Assistant。

## 配置

1. 设置 → 设备与服务 → 添加集成 → 搜索「常州港华燃气」；
2. 把下面这条链接发到微信「文件传输助手」，在微信里点开：

   ```
   https://open.weixin.qq.com/connect/oauth2/authorize?appid=wx425047e2d2a43ca3&redirect_uri=https%3A%2F%2Fweixin.96077.com%2Foauth_noop&response_type=code&scope=snsapi_base&state=1#wechat_redirect
   ```

3. 跳转后页面可能是空白或 404，点右上角「…」→「复制链接」；
4. 把复制到的整条链接粘贴到集成表单里提交。

集成会用链接里的 `code` 换取登录态 `sysid`，并自动识别该微信绑定的户号（多个户号会让你选）。`code` 约 5 分钟有效。

登录态过期后 HA 会提示「重新授权」，重复第 2–4 步即可，不需要抓包。

## 说明

- 数据来自 `weixin.96077.com` 的 H5 接口（`POST /dbg/post`，body 里带 `service` 名），非官方公开 API；
- 只调用查询类接口，不涉及缴费、开户、改资料；
- 集成不向任何第三方上传数据，`sysid` 只保存在你的 HA 配置条目里；
- 港华后端只下发叶子证书、缺少 DigiCert 中间证书，集成内已附带该公共中间证书，**没有关闭 TLS 校验**；
- 金坛港华（`jintan.towngasvcc.com`）属于另一套港华网上营业厅平台，请使用 towngasvcc 系集成，不要用这个。

## License

MIT
