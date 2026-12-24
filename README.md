# tvbox-config
仿照的这个网页https://github.com/Lightconer/tvbox-ysc-config
用workbuddy建立了自己的源，不太懂，也可能爬的作者的。

TVBox / FongMi 影视 多源聚合配置（净化增强版），由 GitHub Actions 每日自动更新。

## 使用方式

在 FongMi 影视 / TVBox 中，进入「设置 → 点播」，填入以下任一地址：

**聚合单仓（推荐，全部源合并去重）：**

```
https://fastly.jsdelivr.net/gh/freeformgrit/tvbox-config@main/output/单仓聚合.json
```

**多仓订阅：**

```
https://fastly.jsdelivr.net/gh/freeformgrit/tvbox-config@main/output/多仓订阅.json
```

**单源（按需）：**

```
https://fastly.jsdelivr.net/gh/freeformgrit/tvbox-config@main/output/老刘备.json
```

## 聚合源

肥猫、饭太硬、王二小、老刘备、小马、讴歌、4K小盒子、小盒子单仓、拾光多仓、挺好分享多仓等公开接口。

## 自动化

- 每天 02:00 / 14:00（UTC）自动拉取各源最新配置并聚合
- 【增强】自动清理失效域名（如 `material.1989.click`），避免客户端加载超时

> 仅供学习交流，请遵守当地法律法规，请勿商用。

<!-- STATUS_START -->
> 🔄 最近更新：2026-12-25 03:44:57（北京时间） · 成功 **8/10** 个源

| 配置源 | 状态 | 使用地址 |
| --- | --- | --- |
| 肥猫 | ✅ 成功 | `http://肥猫.net/tv` |
| 饭太硬 | ❌ 失败 | HTTPConnectionPool(host='www.xn--sss604efuw.xyz', port=80... |
| 王二小 | ✅ 成功 | `https://d.kstore.dev/download/9280/wex.json` |
| 老刘备 | ✅ 成功 | `https://raw.liucn.cc/box/m.json` |
| 小马 | ✅ 成功 | `https://szyyds.cn/tv/x.json` |
| 讴歌 | ❌ 失败 | HTTPSConnectionPool(host='xn--dkw0c.v.nxog.top', port=443... |
| 4K小盒子 | ✅ 成功 | `http://xhztv.top/4k.json` |
| 小盒子单仓 | ✅ 成功 | `http://xhztv.top/xhz` |
| 拾光多仓 | ✅ 成功 | `http://xmbjm.fh4u.org/dc.txt` |
| 挺好分享多仓 | ✅ 成功 | `http://ztha.top/TVBox/GYCK.json` |
<!-- STATUS_END -->
