"""Start a loopback-only single-owner preview with a prompted secret."""
import getpass
import os
import uvicorn

def main():
    password=getpass.getpass("Local owner password (20+ characters): ")
    if not 20<=len(password)<=256 or password!=getpass.getpass("Confirm password: "):
        raise SystemExit("Passwords do not match or are outside the length limit.")
    os.environ["CAREER_MODE"]="protected-local"
    os.environ["CAREER_LOCAL_PASSWORD"]=password
    uvicorn.run("app.main:app",host="127.0.0.1",port=8000,proxy_headers=False,access_log=False)

if __name__=="__main__":
    main()
