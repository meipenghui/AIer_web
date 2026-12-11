import socket
import time
from urllib.request import Request, urlopen


def dns_test(host):
    try:
        return "OK   dns  {} -> {}".format(host, socket.gethostbyname(host))
    except Exception as e:
        return "FAIL dns  {} -> {}: {}".format(host, type(e).__name__, e)


def tcp_test(host, port, timeout=8):
    t0 = time.time()
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return "OK   tcp  {}:{} ({}ms)".format(host, port, int((time.time() - t0) * 1000))
    except Exception as e:
        return "FAIL tcp  {}:{} -> {}: {}".format(host, port, type(e).__name__, e)


def http_test(url, timeout=10):
    t0 = time.time()
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        r = urlopen(req, timeout=timeout)
        body = r.read(200)
        return "OK   http {} -> {} ({}ms, {}B)".format(
            url, r.status, int((time.time() - t0) * 1000), len(body)
        )
    except Exception as e:
        return "FAIL http {} -> {}: {}".format(url, type(e).__name__, e)


if __name__ == "__main__":
    for line in (
        dns_test("www.baidu.com"),
        dns_test("pypi.org"),
        tcp_test("1.1.1.1", 53),
        tcp_test("8.8.8.8", 53),
        http_test("https://www.baidu.com"),
        http_test("https://pypi.org/simple/"),
    ):
        print(line)
