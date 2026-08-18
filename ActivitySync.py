import base64
from datetime import datetime
from zoneinfo import ZoneInfo
import os
import requests
import json
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_v1_5
import hashlib


# =========================
# iGPSPORT 新版 API
# =========================

IGP_BASE_URL = "https://prod.zh.igpsport.com/service/"
IGP_LOGIN_URL = IGP_BASE_URL + "auth/account/login"
IGP_ACTIVITY_URL = IGP_BASE_URL + "web-gateway/web-analyze/activity/"
IGP_QUERY_URL = IGP_ACTIVITY_URL + "queryMyActivity"
IGP_DETAIL_URL = IGP_ACTIVITY_URL + "queryActivityDetail/"
IGP_DOWNLOAD_URL = IGP_ACTIVITY_URL + "getDownloadUrl/"


# =========================
# 行者 API
# =========================

XINGZHE_LOGIN_URL = "https://www.imxingzhe.com/api/v1/user/login/"
XINGZHE_WORKOUT_URL = "https://www.imxingzhe.com/api/v1/pgworkout/?offset=0&limit=100&sport=3&year=&month="
XINGZHE_UPLOAD_URL = "https://www.imxingzhe.com/api/v1/fit/upload/"


# 行者密码加密公钥
XINGZHE_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDmuQkBbijudDAJgfffDeeIButq
WHZvUwcRuvWdg89393FSdz3IJUHc0rgI/S3WuU8N0VePJLmVAZtCOK4qe4FY/eKm
WpJmn7JfXB4HTMWjPVoyRZmSYjW4L8GrWmh51Qj7DwpTADadF3aq04o+s1b8LXJa
8r6+TIqqL5WUHtRqmQIDAQAB
-----END PUBLIC KEY-----
"""


def encrypt_xingzhe_password(password):
    rsa = RSA.importKey(XINGZHE_PUBLIC_KEY)
    cipher = PKCS1_v1_5.new(rsa)
    return base64.b64encode(
        cipher.encrypt(password.encode())
    ).decode()


# =========================
# iGPSPORT
# =========================

def igpsport_login(username, password):
    print("正在登录 iGPSPORT...")

    session = requests.Session()

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "timezone": "Asia/Shanghai",
        "qiwu-app-version": "1.0.0",
    }

    data = {
        "appId": "igpsport-web",
        "username": username,
        "password": password,
    }

    try:
        res = session.post(
            IGP_LOGIN_URL,
            json=data,
            headers=headers,
            timeout=30,
        )
    except Exception as e:
        print("iGPSPORT 网络连接失败:", e)
        return None

    print("iGPSPORT 登录 HTTP 状态:", res.status_code)

    if not res.ok:
        print("iGPSPORT 登录失败:", res.text[:500])
        return None

    try:
        result = res.json()
    except Exception:
        print("iGPSPORT 返回的数据不是 JSON:")
        print(res.text[:500])
        return None

    access_token = result.get("data", {}).get("access_token")

    if not access_token:
        print("没有获取到 iGPSPORT access_token")
        print("服务器返回:", result)
        return None

    session.headers.update({
        "Authorization": "Bearer " + access_token,
        "Accept": "application/json, text/plain, */*",
        "timezone": "Asia/Shanghai",
        "qiwu-app-version": "1.0.0",
    })

    print("iGPSPORT 登录成功")

    return session


def get_igpsport_activities(session):
    """
    获取 iGPSPORT 全部骑行记录。
    使用新版 queryMyActivity 接口。
    """

    activities = []

    page = 1
    page_size = 20

    while True:

        params = {
            "pageNo": str(page),
            "pageSize": str(page_size),
            "reqType": "0",   # FIT
            "sort": "1",
        }

        print("获取 iGPSPORT 活动列表，第", page, "页")

        res = session.get(
            IGP_QUERY_URL,
            params=params,
            timeout=30,
        )

        if not res.ok:
            print("获取 iGPSPORT 活动失败:", res.status_code)
            print(res.text[:500])
            break

        try:
            result = res.json()
        except Exception:
            print("活动列表返回不是 JSON")
            print(res.text[:500])
            break

        data = result.get("data", {})

        rows = data.get("rows", [])

        if not rows:
            break

        activities.extend(rows)

        total_page = data.get("totalPage", 1)

        print(
            "本页:",
            len(rows),
            "条，累计:",
            len(activities),
            "条，共:",
            total_page,
            "页",
        )

        if page >= total_page:
            break

        page += 1

    print("iGPSPORT 共获取", len(activities), "条活动")

    return activities


def get_igpsport_activity_detail(session, ride_id):

    url = IGP_DETAIL_URL + str(ride_id)

    res = session.get(
        url,
        timeout=30,
    )

    if not res.ok:
        print(
            "获取活动详情失败:",
            ride_id,
            res.status_code,
        )
        return None

    try:
        result = res.json()
    except Exception:
        print("活动详情不是 JSON:", ride_id)
        return None

    return result.get("data", {})


def get_igpsport_fit(session, ride_id):

    url = IGP_DOWNLOAD_URL + str(ride_id)

    res = session.get(
        url,
        timeout=30,
    )

    if not res.ok:
        print(
            "获取 FIT 下载地址失败:",
            ride_id,
            res.status_code,
        )
        return None

    try:
        result = res.json()
    except Exception:
        print("FIT 下载接口返回不是 JSON")
        return None

    fit_url = result.get("data")

    if not fit_url:
        print("没有找到 FIT URL:", ride_id)
        return None

    print("下载 FIT:", ride_id)

    fit_res = session.get(
        fit_url,
        timeout=60,
    )

    if not fit_res.ok:
        print(
            "FIT 下载失败:",
            ride_id,
            fit_res.status_code,
        )
        return None

    return fit_res.content


# =========================
# 行者
# =========================

def xingzhe_login(username, password):

    print("正在登录行者...")

    session = requests.Session()

    encrypted_password = encrypt_xingzhe_password(password)

    data = {
        "account": username,
        "password": encrypted_password,
    }

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
        ),
        "Accept-Encoding": "gzip, deflate",
    }

    try:
        res = session.post(
            XINGZHE_LOGIN_URL,
            json=data,
            headers=headers,
            timeout=30,
        )
    except Exception as e:
        print("行者网络连接失败:", e)
        return None

    print("行者登录 HTTP 状态:", res.status_code)

    if res.status_code != 200:
        print("行者登录失败:")
        print(res.text[:500])
        return None

    try:
        result = res.json()
    except Exception:
        print("行者返回不是 JSON")
        print(res.text[:500])
        return None

    if "data" not in result:
        print("行者登录返回异常:", result)
        return None

    print(
        "行者登录成功:",
        result["data"].get("username", "")
    )

    return session


def get_xingzhe_activities(session):

    print("获取行者已有骑行记录...")

    res = session.get(
        XINGZHE_WORKOUT_URL,
        timeout=30,
    )

    if not res.ok:
        print(
            "获取行者骑行记录失败:",
            res.status_code,
        )
        print(res.text[:500])
        return []

    try:
        result = res.json()
    except Exception:
        print("行者骑行数据不是 JSON")
        return []

    return result.get("data", {}).get("data", [])


def datetime_to_timestamp_ms(start_time):

    if not start_time:
        return None

    formats = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
    ]

    dt = None

    for fmt in formats:
        try:
            dt = datetime.strptime(
                start_time,
                fmt,
            )
            break
        except ValueError:
            pass

    if dt is None:
        print("无法解析时间:", start_time)
        return None

    dt = dt.replace(
        tzinfo=ZoneInfo("Asia/Shanghai")
    )

    return int(dt.timestamp() * 1000)


def upload_to_xingzhe(
    session,
    fit_data,
    start_time,
):

    filename = (
        start_time.replace(":", "-")
        .replace(" ", "_")
        + ".fit"
    )

    md5 = hashlib.md5(fit_data).hexdigest()

    data = {
        "file_source": (
            None,
            "undefined",
            None,
        ),

        "fit_filename": (
            None,
            filename,
            None,
        ),

        "md5": (
            None,
            md5,
            None,
        ),

        "name": (
            None,
            "IGPSPORT-" + start_time,
            None,
        ),

        "sport": (
            None,
            "3",
            None,
        ),

        "fit_file": (
            filename,
            fit_data,
            "application/octet-stream",
        ),
    }

    res = session.post(
        XINGZHE_UPLOAD_URL,
        files=data,
        timeout=120,
    )

    print(
        "行者上传:",
        res.status_code,
        res.text[:500],
    )

    return res.ok


# =========================
# 主同步程序
# =========================

def syncData(
    igpsport_username,
    igpsport_password,
    xingzhe_username,
    xingzhe_password,
):

    # -------------------------
    # 1. 登录 iGPSPORT
    # -------------------------

    igp_session = igpsport_login(
        igpsport_username,
        igpsport_password,
    )

    if igp_session is None:
        print("iGPSPORT 登录失败，程序结束")
        return False

    # -------------------------
    # 2. 获取 iGPSPORT 活动
    # -------------------------

    igp_activities = get_igpsport_activities(
        igp_session
    )

    if not igp_activities:
        print("iGPSPORT 没有找到活动")
        return True

    # -------------------------
    # 3. 登录行者
    # -------------------------

    xz_session = xingzhe_login(
        xingzhe_username,
        xingzhe_password,
    )

    if xz_session is None:
        print("行者登录失败，程序结束")
        return False

    # -------------------------
    # 4. 获取行者已有活动
    # -------------------------

    xz_activities = get_xingzhe_activities(
        xz_session
    )

    xz_times = set()

    for item in xz_activities:

        start_time = item.get("start_time")

        if start_time is not None:
            xz_times.add(int(start_time))

    print(
        "行者已有活动时间:",
        len(xz_times),
    )

    # -------------------------
    # 5. 检查并同步
    # -------------------------

    sync_count = 0

    for item in igp_activities:

        ride_id = item.get("rideId")

        if not ride_id:
            continue

        print(
            "\n检查 iGPSPORT 活动:",
            ride_id,
        )

        # 获取详情
        detail = get_igpsport_activity_detail(
            igp_session,
            ride_id,
        )

        if not detail:
            print("无法获取活动详情")
            continue

        start_time = detail.get("startTime")

        fit_url = detail.get("fitUrl")

        if not start_time:
            print("没有 startTime，跳过")
            continue

        timestamp_ms = datetime_to_timestamp_ms(
            start_time
        )

        if timestamp_ms is None:
            continue

        # 已经在行者
        if timestamp_ms in xz_times:
            print(
                "行者已经存在:",
                start_time,
            )
            continue

        print(
            "发现新的骑行:",
            start_time,
            "rideId:",
            ride_id,
        )

        # -------------------------
        # 6. 下载 FIT
        # -------------------------

        fit_data = None

        # 优先使用详情里的 fitUrl
        if fit_url:
            print("使用活动详情 fitUrl")
            fit_res = igp_session.get(
                fit_url,
                timeout=60,
            )

            if fit_res.ok:
                fit_data = fit_res.content

        # 如果详情没有 fitUrl，则使用 getDownloadUrl
        if not fit_data:
            print("尝试 getDownloadUrl")
            fit_data = get_igpsport_fit(
                igp_session,
                ride_id,
            )

        if not fit_data:
            print(
                "FIT 获取失败，跳过:",
                ride_id,
            )
            continue

        print(
            "FIT 大小:",
            len(fit_data),
            "bytes",
        )

        # -------------------------
        # 7. 上传行者
        # -------------------------

        success = upload_to_xingzhe(
            xz_session,
            fit_data,
            start_time,
        )

        if success:
            print(
                "同步成功:",
                start_time,
            )
            sync_count += 1

            xz_times.add(timestamp_ms)

        else:
            print(
                "同步失败:",
                start_time,
            )

    print(
        "\n本次同步完成，共同步:",
        sync_count,
        "条",
    )

    return True


# =========================
# 程序入口
# =========================

if __name__ == "__main__":

    igpsport_username = os.getenv(
        "USERNAME"
    )

    igpsport_password = os.getenv(
        "PASSWORD"
    )

    xingzhe_username = os.getenv(
        "XINGZHE_USERNAME"
    )

    xingzhe_password = os.getenv(
        "XINGZHE_PASSWORD"
    )

    print("================================")
    print("iGPSPORT → 行者 自动同步")
    print("================================")

    if not igpsport_username:
        print("错误：USERNAME 未设置")
        raise SystemExit(1)

    if not igpsport_password:
        print("错误：PASSWORD 未设置")
        raise SystemExit(1)

    if not xingzhe_username:
        print("错误：XINGZHE_USERNAME 未设置")
        raise SystemExit(1)

    if not xingzhe_password:
        print("错误：XINGZHE_PASSWORD 未设置")
        raise SystemExit(1)

    syncData(
        igpsport_username,
        igpsport_password,
        xingzhe_username,
        xingzhe_password,
    )
    
