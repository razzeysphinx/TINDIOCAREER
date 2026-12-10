"""Interactive local backup/recovery; passphrases never enter command arguments."""
import argparse
import getpass
from app.backup import create_backup,restore_backup

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("create","restore"))
    parser.add_argument("source")
    parser.add_argument("destination")
    args=parser.parse_args()
    password=getpass.getpass("Backup passphrase (20+ characters): ")
    if args.action=="create":
        if password!=getpass.getpass("Confirm backup passphrase: "):
            raise SystemExit("Passphrases do not match.")
        create_backup(args.source,args.destination,password)
        print("Encrypted local backup created. Verify by restoring to a NEW isolated path.")
    else:
        restore_backup(args.source,args.destination,password)
        print("Authenticated backup restored to a NEW plaintext SQLite file; live source disabled.")

if __name__=="__main__":
    main()
