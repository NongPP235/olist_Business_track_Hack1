from pathlib import Path
from urllib.parse import unquote,urlsplit
import json
import pytest
from dotenv import dotenv_values
from fastapi.testclient import TestClient
from app import app
from scripts.configure_supabase import database_url_with_password,write_env

ROOT=Path(__file__).resolve().parents[1]


def test_project_template_encodes_reserved_password_characters():
    template=dotenv_values(ROOT/'.env.example')['DATABASE_URL']
    password="a@b:/?#% $'\\[]{}"
    uri=database_url_with_password(template,password)
    parts=urlsplit(uri)
    assert parts.hostname=='aws-0-ap-southeast-2.pooler.supabase.com'
    assert parts.username=='postgres.rtzuybghelwvzrrfjqid' and parts.port==6543
    assert unquote(parts.password)==password and parts.path=='/postgres'
    assert parts.query=='sslmode=require'


def test_empty_password_does_not_create_an_env_file(tmp_path):
    target=tmp_path/'.env'
    with pytest.raises(ValueError):write_env(ROOT/'.env.example',target,'')
    assert not target.exists()


def test_env_write_preserves_other_keys_and_requires_explicit_replacement(tmp_path):
    target=tmp_path/'.env'
    target.write_text('OLIST_CASE_DB=local.sqlite3\n',encoding='utf-8')
    write_env(ROOT/'.env.example',target,'fake@password')
    values=dotenv_values(target)
    assert values['OLIST_CASE_DB']=='local.sqlite3'
    assert unquote(urlsplit(values['DATABASE_URL']).password)=='fake@password'
    original=target.read_bytes()
    with pytest.raises(ValueError):write_env(ROOT/'.env.example',target,'different')
    assert target.read_bytes()==original
    write_env(ROOT/'.env.example',target,'different',replace=True)
    assert unquote(urlsplit(dotenv_values(target)['DATABASE_URL']).password)=='different'


def test_interactive_setup_never_prints_the_password_or_uri(tmp_path,monkeypatch,capsys):
    import scripts.configure_supabase as setup
    (tmp_path/'.env.example').write_bytes((ROOT/'.env.example').read_bytes())
    monkeypatch.setattr(setup,'ROOT',tmp_path)
    monkeypatch.setattr(setup.sys,'argv',['configure_supabase.py'])
    monkeypatch.setattr(setup.sys.stdin,'isatty',lambda:True)
    secret='private@password#for-test'
    monkeypatch.setattr(setup.getpass,'getpass',lambda prompt:secret)
    assert setup.main()==0
    output=capsys.readouterr().out
    assert secret not in output and 'postgresql://' not in output
    assert unquote(urlsplit(dotenv_values(tmp_path/'.env')['DATABASE_URL']).password)==secret


@pytest.mark.parametrize('encoded',[False,True])
def test_placeholder_fails_before_a_network_connection(monkeypatch,encoded):
    import psycopg
    template=dotenv_values(ROOT/'.env.example')['DATABASE_URL']
    if encoded:template=template.replace('[YOUR-DATABASE-PASSWORD]','%5BYOUR-DATABASE-PASSWORD%5D')
    monkeypatch.setenv('DATABASE_URL',template)
    def forbidden(*args,**kwargs):raise AssertionError('placeholder must never reach the network')
    monkeypatch.setattr(psycopg,'connect',forbidden)
    response=TestClient(app).get('/api/operations/cases')
    assert response.status_code==503 and 'ช่องตัวอย่าง' in response.json()['detail']
    assert 'rtzuybghelwvzrrfjqid' not in response.text


def test_vercel_compute_regions_match_the_supplied_pooler_region():
    for name in ['vercel.json','frontend/vercel.json']:
        assert json.loads((ROOT/name).read_text(encoding='utf-8'))['regions']==['syd1']
