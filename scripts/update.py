#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TVBox / FongMi 影视 配置自动更新脚本（净化增强版）
=====================================================
功能：
  1. 读取 config/sources.json 中的配置源列表
  2. 对每个源依次尝试"主线 + 备用"多个地址，自动做中文域名 punycode 转换
  3. 校验返回内容是否为合法的 TVBox/影视仓 单仓配置（含 sites/spiders/lives 等）或多仓订阅（顶层 urls 数组）
  4. 将每个源的最新配置保存到 output/<id>.json
  5. 生成多仓订阅文件 output/多仓订阅.json
  6. 生成聚合单仓 output/单仓聚合.json（所有源 sites/lives/parses 合并去重）
  7. 【增强】自动清理失效域名：剔除 lives 中 epg/url 指向已失效域名（DNS 无记录）的字段，避免客户端整页"连线超时"
  8. 生成 shields 徽章 output/shield.json，并把各源状态写回 README

兼容：GitHub Actions 自动运行 与 本地手动运行。
用法：python scripts/update.py
"""
import datetime
import json
import os
import socket
import sys
import time
import urllib.parse

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(ROOT, "config", "sources.json")
OUTPUT_DIR = os.path.join(ROOT, "output")

DEFAULT_REPO = "freeformgrit/tvbox-config"

USER_AGENT = "Mozilla/5.0"
TIMEOUT = 15
MAX_RETRIES = 2
RETRY_BACKOFF = 2
URL_INTERVAL = 1.0
SOURCE_INTERVAL = 2

TVBOX_KEYS = ("sites", "spiders", "lives", "store", "exts", "parses", "flags")
MULTI_KEYS = ("urls", "订阅")

# 【增强】已知失效/需清理的域名（这些域名 DNS 无记录，会导致客户端下载卡死）
BLOCKED_DOMAINS = (
    "material.1989.click",
)


def _strip_js_comments(text: str) -> str:
    lines = text.split("\n")
    return "\n".join(ln for ln in lines if not ln.lstrip().startswith("//"))


def parse_json_lenient(text: str):
    text = text.lstrip("\ufeff").strip()
    text = _strip_js_comments(text)
    try:
        return json.loads(text, strict=False)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder(strict=False)
        try:
            obj, _ = decoder.raw_decode(text)
            return obj
        except Exception:
            raise


def idn_encode(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    try:
        host = parsed.hostname.encode("idna").decode("ascii")
    except Exception:
        host = parsed.hostname
    if host is None:
        return url
    netloc = host
    if parsed.port:
        netloc = f"{host}:{parsed.port}"
    if parsed.username:
        auth = parsed.username
        if parsed.password:
            auth += f":{parsed.password}"
        netloc = f"{auth}@{netloc}"
    return urllib.parse.urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))


def is_valid_tvbox_config(data) -> bool:
    if not isinstance(data, dict):
        return False
    if any(k in data for k in MULTI_KEYS):
        return True
    return any(k in data for k in TVBOX_KEYS)


def _should_retry(err, resp_text_len=-1):
    if isinstance(err, (requests.exceptions.Timeout, requests.exceptions.ConnectionError)):
        return True
    return False


def fetch_config(url: str) -> dict:
    last_err = None
    resp = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            target = idn_encode(url)
            resp = requests.get(
                target,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json,text/plain,*/*",
                },
                timeout=TIMEOUT,
                allow_redirects=True,
            )
            resp.raise_for_status()
            data = parse_json_lenient(resp.text)
            if not is_valid_tvbox_config(data):
                raise ValueError("返回内容不是 TVBox 配置（缺少 sites/spiders/lives 或 urls 字段）")
            return data
        except Exception as e:
            last_err = e
            if _should_retry(e) and attempt < MAX_RETRIES:
                wait = RETRY_BACKOFF * attempt * 2
                print(f"      (第 {attempt} 次失败：{e}，{wait}s 后重试)")
                time.sleep(wait)
            else:
                break
    raise last_err


# ============ 【增强】失效域名清理 ============

def _domain_resolves(host: str) -> bool:
    """用系统 DNS 探测域名是否可解析；解析失败返回 False。"""
    try:
        socket.getaddrinfo(host, None)
        return True
    except socket.gaierror:
        return False


def _host_of(url: str) -> str:
    try:
        return urllib.parse.urlsplit(url).hostname or ""
    except Exception:
        return ""


def clean_broken_domains(data: dict) -> dict:
    """【增强】清理配置中指向失效域名的字段：
    - 命中 BLOCKED_DOMAINS 的域名直接剔除对应字段
    - 对 lives 里的 epg 字段做一次 DNS 探测，失效则清空（仅清 epg，保留直播源本身）
    返回清理后的 data（原地修改并返回）。
    """
    lives = data.get("lives") or []
    cleaned_epg = 0
    for lv in lives:
        if not isinstance(lv, dict):
            continue
        for key in ("epg", "url"):
            val = lv.get(key)
            if not isinstance(val, str) or not val.startswith("http"):
                continue
            host = _host_of(val)
            if not host:
                continue
            blocked = any(bd in host for bd in BLOCKED_DOMAINS)
            if blocked or not _domain_resolves(host):
                if key == "epg":
                    # epg 只是节目表，清空不影响直播观看
                    lv[key] = ""
                    cleaned_epg += 1
                # url 是直播源本体，DNS 探测不稳定时不轻易删，仅对明确封禁域名处理
                elif blocked:
                    lv[key] = ""
                    cleaned_epg += 1
    if cleaned_epg:
        print(f"      【清理】已清理 {cleaned_epg} 处失效域名引用")
    return data


# ============ 聚合逻辑 ============

def _merge_list(fetched, field):
    seen = set()
    out = []
    for _sid, _name, data in fetched:
        for item in data.get(field, []) or []:
            if isinstance(item, dict):
                ident = item.get("name") or item.get("url") or json.dumps(item, ensure_ascii=False, sort_keys=True)
            else:
                ident = str(item)
            if ident in seen:
                continue
            seen.add(ident)
            out.append(item)
    return out


def merge_configs(fetched):
    if not fetched:
        return None
    _base_sid, base_name, base = fetched[0]
    merged = {}
    skip = {"sites", "lives", "parses", "doh", "rules", "flags", "exts", "ads"}
    for k, v in base.items():
        if k not in skip:
            merged[k] = v
    merged["warningText"] = (
        f"本配置由 {len(fetched)} 个公开源自动聚合（含{base_name}等），仅供学习交流，请勿商用"
    )

    seen_keys = set()
    sites = []
    for sid, _name, data in fetched:
        for s in data.get("sites", []) or []:
            if not isinstance(s, dict):
                continue
            key = s.get("key")
            if key is None:
                key = json.dumps(s, ensure_ascii=False, sort_keys=True)
            new_key = key
            if key in seen_keys:
                new_key = f"{sid}_{key}"
            if new_key in seen_keys:
                continue
            seen_keys.add(new_key)
            if new_key != key:
                s = dict(s)
                s["key"] = new_key
            sites.append(s)
    merged["sites"] = sites

    for field in ("lives", "parses", "doh", "rules", "flags", "exts"):
        merged[field] = _merge_list(fetched, field)

    # 【增强】聚合后再做一次失效域名清理
    merged = clean_broken_domains(merged)
    return merged


def load_sources():
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return cfg.get("sources", [])


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    sources = load_sources()
    fetched = []
    status_sources = []
    ok_count = 0
    total = len(sources)
    updated_at = (datetime.datetime.utcnow() + datetime.timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")

    print(f"开始更新 {total} 个配置源 ...")
    for src in sources:
        sid = src["id"]
        name = src["name"]
        urls = src.get("urls", [])
        data = None
        used_url = None
        err = ""
        for url in urls:
            try:
                print(f"  [{name}] 尝试 {url}")
                data = fetch_config(url)
                used_url = url
                break
            except Exception as e:
                err = str(e)
                print(f"     ✗ {e}")
                time.sleep(URL_INTERVAL)
        if data is not None:
            # 【增强】单源也做清理
            data = clean_broken_domains(data)
            out_path = os.path.join(OUTPUT_DIR, f"{sid}.json")
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            fetched.append((sid, name, data))
            ok_count += 1
            status_sources.append({"id": sid, "name": name, "ok": True, "used_url": used_url})
        else:
            status_sources.append({"id": sid, "name": name, "ok": False, "error": err})
        time.sleep(SOURCE_INTERVAL)

    # 写多仓订阅
    multi = {
        "urls": [
            {"name": s["name"], "url": f"https://raw.githubusercontent.com/{DEFAULT_REPO}/main/output/{s['id']}.json"}
            for s in status_sources if s["ok"]
        ]
    }
    with open(os.path.join(OUTPUT_DIR, "多仓订阅.json"), "w", encoding="utf-8") as f:
        json.dump(multi, f, ensure_ascii=False)

    # 写聚合单仓
    merged = merge_configs(fetched)
    if merged:
        with open(os.path.join(OUTPUT_DIR, "单仓聚合.json"), "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False)
        print(f"\n聚合完成：{len(merged.get('sites', []))} 站点 / {len(merged.get('lives', []))} 直播 / {len(merged.get('parses', []))} 解析")
    else:
        print("\n⚠ 无任何源成功，未生成聚合单仓")

    # 写状态徽章
    badge = {"schemaVersion": 1, "label": "tvbox-config", "message": f"{ok_count}/{total} 源", "color": "green" if ok_count == total else "yellow"}
    with open(os.path.join(OUTPUT_DIR, "shield.json"), "w", encoding="utf-8") as f:
        json.dump(badge, f, ensure_ascii=False)

    status = {"updated_at": updated_at, "sources": status_sources}
    update_readme(status, ok_count, total)
    print(f"\n完成：成功 {ok_count}/{total} 个源（{updated_at}）")


README_PATH = os.path.join(ROOT, "README.md")
STATUS_START = "<!-- STATUS_START -->"
STATUS_END = "<!-- STATUS_END -->"


def update_readme(status, ok_count, total):
    if not os.path.exists(README_PATH):
        return
    with open(README_PATH, "r", encoding="utf-8") as f:
        readme = f.read()
    if STATUS_START not in readme or STATUS_END not in readme:
        return
    lines = [f"> 🔄 最近更新：{status['updated_at']}（北京时间） · 成功 **{ok_count}/{total}** 个源", ""]
    lines.append("| 配置源 | 状态 | 使用地址 |")
    lines.append("| --- | --- | --- |")
    for s in status["sources"]:
        if s["ok"]:
            lines.append(f"| {s['name']} | ✅ 成功 | `{s['used_url']}` |")
        else:
            err = (s.get("error") or "").replace("|", "/")
            if len(err) > 60:
                err = err[:57] + "..."
            lines.append(f"| {s['name']} | ❌ 失败 | {err} |")
    block = "\n".join(lines)
    prefix = readme.split(STATUS_START, 1)[0]
    suffix = readme.split(STATUS_END, 1)[1]
    new_readme = f"{prefix}{STATUS_START}\n{block}\n{STATUS_END}{suffix}"
    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(new_readme)


if __name__ == "__main__":
    main()
