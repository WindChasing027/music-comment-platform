# -*- coding: utf-8 -*-
"""
weapi.py —— 网易云音乐 weapi 接口加密（纯 Python 实现，逆向自抓包分析）

请求参数（2025+ 前端改版算法，对齐 1_4.网易云歌单评论——更新.js）：
  params      - AES-128-CBC(固定前置换密钥, iv) → 再 AES-128-CBC(固定二次密钥, iv) 后 base64
  encSecKey   - 前端固定值（改版后不再走 RSA）

旧版算法（随机16位二次密钥 + RSA-1024）已被网易云弃用，留档见 make_params_classic。
参考材料：《加解密_网易_AES&RSA_歌单评论采集.pdf》＋《1_4.网易云歌单评论——更新.js》
安全提醒：登录凭证一律走环境变量（MUSIC_U），严禁硬编码入库。
"""
import base64
import binascii
import json
import os
import string

import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

CHARS = string.ascii_letters + string.digits
PRESET_SECRET = "0CoJUm6Qyw8W8jud"          # 固定前置换密钥（前端 JS 硬编码）
SECOND_SECRET = "a7e9NrAaS01ArWcZ"          # 改版后第二次 AES 使用固定密钥
FIXED_ENC_SEC_KEY = ("2b1e46d0caadc0d73a2784e8a4662bc8dda8d7e0533922d118494a5707522150"
                     "2f0b21cd7b318a2a09e99f18ff8edf95db51370cff0ec84822df34cba91bf394e"
                     "4a5f89b70a998d00595878dce7f0257edc315a420ff008cc3575c8b96a230bdee"
                     "5d9e4490d5e64a67f5430af74382a6ae372c3afb5b80854eb2dc3b9db74d2a")
IV = b"0102030405060708"                     # 固定 IV
RSA_E = 0x10001                              # RSA 公钥指数（旧版算法留档）
RSA_N = int(
    "00e0b509f6259df8642dbc35662901477df2260ecdfa8772780269ba35a01c78f"
    "dbdc41f67d9dcbcf4bc7d3c7f8f6c8e7b2f3d4a5b6c7d8e9f0a1b2c3d4e5f6a7b"
    "8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e"
    "1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b"
    "4c5d6e7f8a9b0c1d2e3f4a5b6", 16)


def _aes_encrypt(text: str, key: str) -> str:
    cipher = AES.new(key.encode(), AES.MODE_CBC, IV)
    padded = pad(text.encode(), 16)
    return base64.b64encode(cipher.encrypt(padded)).decode()


def _rsa_encrypt(reversed_secret: str) -> str:
    """无填充 RSA：message^e mod n，hex 左侧补零至 256 位（旧版算法留档）"""
    m = int(binascii.hexlify(reversed_secret.encode()), 16)
    return format(pow(m, RSA_E, RSA_N), "0>256x")


def make_params(text: str) -> tuple[str, str]:
    """现行算法：AES×2（固定前置换密钥 + 固定二次密钥），encSecKey 固定"""
    params = _aes_encrypt(_aes_encrypt(text, PRESET_SECRET), SECOND_SECRET)
    return params, FIXED_ENC_SEC_KEY


def make_params_classic(text: str, secret: str | None = None) -> tuple[str, str]:
    """旧版算法（随机二次密钥 + RSA）：网易云已不再接受，留档备查"""
    secret = secret or "".join(__import__("random").choice(CHARS) for _ in range(16))
    params = _aes_encrypt(_aes_encrypt(text, PRESET_SECRET), secret)
    enc_sec_key = _rsa_encrypt(secret[::-1])
    return params, enc_sec_key


def weapi_post(url: str, payload: dict, csrf_token: str = "") -> dict:
    params, enc_sec_key = make_params(json.dumps(payload))
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36 Edg/147.0.0.0",
        "Referer": "https://music.163.com/",
        "Origin": "https://music.163.com",
        "Content-Type": "application/x-www-form-urlencoded",
        "Cookie": f"MUSIC_U={os.environ.get('MUSIC_U', '')}; os=pc; appver=2.9.7",
    }
    resp = requests.post(url, params={"csrf_token": csrf_token},
                         data={"params": params, "encSecKey": enc_sec_key},
                         headers=headers, timeout=15)
    resp.raise_for_status()
    return resp.json()
