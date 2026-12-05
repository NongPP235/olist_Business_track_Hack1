"""Configure only the ignored local .env. No password argument, output or network call."""
from pathlib import Path
from urllib.parse import quote,urlsplit
import argparse
import getpass
import sys

ROOT=Path(__file__).resolve().parents[1]
if (ROOT/'.web_deps').exists():sys.path.insert(0,str(ROOT/'.web_deps'))
from dotenv import dotenv_values,set_key

MARKER='[YOUR-DATABASE-PASSWORD]'


def database_url_with_password(template,password):
    if not password:raise ValueError('ยังไม่ได้กรอกรหัสผ่าน จึงยังไม่สร้างไฟล์ .env')
    if template.count(MARKER)!=1:
        raise ValueError('แม่แบบ DATABASE_URL ต้องมีช่อง [YOUR-DATABASE-PASSWORD] หนึ่งตำแหน่ง')
    uri=template.replace(MARKER,quote(password,safe=''))
    parts=urlsplit(uri)
    if parts.scheme not in ('postgres','postgresql') or not parts.hostname or not parts.username:
        raise ValueError('แม่แบบ PostgreSQL URI ไม่ถูกต้อง ตรวจ .env.example')
    return uri


def write_env(template_path,env_path,password,*,replace=False):
    current=dotenv_values(env_path) if env_path.exists() else {}
    if current.get('DATABASE_URL') and not replace:
        raise ValueError('มี DATABASE_URL ใน .env อยู่แล้ว หากต้องการเปลี่ยนให้ใช้ configure-db --replace')
    template=dotenv_values(template_path).get('DATABASE_URL') or ''
    uri=database_url_with_password(template,password)
    set_key(env_path,'DATABASE_URL',uri,quote_mode='always',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replace',action='store_true',help='Replace an existing local DATABASE_URL deliberately.')
    args=parser.parse_args()
    if not sys.stdin.isatty():
        print('เปิดคำสั่งนี้ใน PowerShell แบบโต้ตอบ เพื่อกรอกรหัสผ่านแบบซ่อนตัวอักษร')
        return 1
    existing=dotenv_values(ROOT/'.env').get('DATABASE_URL') if (ROOT/'.env').exists() else None
    if existing and not args.replace:
        print('มี DATABASE_URL ใน .env อยู่แล้ว ใช้ configure-db --replace เมื่อต้องการเปลี่ยน')
        return 1
    try:
        password=getpass.getpass('Supabase Database password (hidden): ')
        write_env(ROOT/'.env.example',ROOT/'.env',password,replace=args.replace)
    except (ValueError,OSError):
        print('ยังไม่ได้บันทึก: ตรวจแม่แบบ/สิทธิ์ไฟล์ และใช้ --replace หากมี DATABASE_URL อยู่แล้ว')
        return 1
    except (EOFError,KeyboardInterrupt):
        print('ยกเลิกการกรอกรหัสผ่าน ยังไม่ได้เปลี่ยนไฟล์ .env')
        return 1
    print('บันทึก DATABASE_URL ใน .env แล้ว รหัสผ่านถูก encode และไม่ถูกแสดงบนหน้าจอ')
    print('ตรวจการเชื่อมต่อแบบอ่านอย่างเดียวด้วย: .\\Run.ps1 cloud-check')
    print('สำหรับ Vercel ให้ใส่ DATABASE_URL จาก .env ใน Environment Variables ของ Backend เท่านั้น')
    return 0


if __name__=='__main__':raise SystemExit(main())
