# tvbox-config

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
<!-- STATUS_END -->
