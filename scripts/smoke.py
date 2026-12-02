"""Manual smoke test for the URL shortener (spec section 5, "Manual smoke test").

Runs the 5 smoke steps against a running server using httpx.

Usage: python scripts/smoke.py [base_url]   (default http://localhost:8000)

Prints "PASS <step>" per step, exits 0 if all pass, exits 1 on the first failure.
"""
import sys
import time

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def check(step, cond, detail=""):
    """Exit non-zero on the first failed check."""
    if not cond:
        print(f"FAIL {step} {detail}")
        sys.exit(1)


def passed(step):
    print(f"PASS {step}")


def main():
    email = f"smoke-{int(time.time())}@x.com"  # unique per run
    password = "password1"
    # follow_redirects=False so we can see the 302 itself
    with httpx.Client(base_url=BASE, follow_redirects=False, timeout=10) as c:
        # Spec section 5 step 1: register, then log in and take the token
        r = c.post("/auth/register", json={"email": email, "password": password})
        check("1 register", r.status_code == 201, r.text)
        r = c.post("/auth/login", json={"email": email, "password": password})
        check("1 login", r.status_code == 200 and "access_token" in r.json(), r.text)
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        passed("1 register and login")

        # Spec section 5 step 2: POST /urls with https://example.com, take short_url
        r = c.post("/urls", json={"long_url": "https://example.com"}, headers=headers)
        check("2 create", r.status_code == 201, r.text)
        code = r.json()["code"]
        short = r.json()["short_url"]
        # Use our base_url plus the code, since short_url uses the server's BASE_URL
        path = f"/{code}"
        check("2 short_url ends with code", short.endswith(code), short)
        passed("2 create link")

        # Spec section 5 step 3: open the short URL, expect 302 to example.com
        r = c.get(path)
        check("3 redirect", r.status_code == 302
              and r.headers.get("location") == "https://example.com", f"{r.status_code} {r.headers}")
        passed("3 redirect 302")

        # Spec section 5 step 4: PUT a new long URL, open again, expect new Location
        new = "https://example.org/new"
        r = c.put(f"/urls/{code}", json={"long_url": new}, headers=headers)
        check("4 update", r.status_code == 200, r.text)
        r = c.get(path)
        check("4 redirect to new url", r.status_code == 302
              and r.headers.get("location") == new, f"{r.status_code} {r.headers}")
        passed("4 update then redirect to new url")

        # Spec section 5 step 5: DELETE the link, open again, expect 404
        r = c.delete(f"/urls/{code}", headers=headers)
        check("5 delete", r.status_code == 204, r.text)
        r = c.get(path)
        check("5 gone after delete", r.status_code == 404, str(r.status_code))
        passed("5 delete then 404")


if __name__ == "__main__":
    main()
