"""Explicit schema migration and one-time documented recovery before deployment."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).with_name('swipe_brain')
sys.path.insert(0, str(ROOT))
from init_db import init_database
from semantic import connection
from restore_inventory import restore, prepare, digest

def prepare_deploy():
    init_database()
    inventory = ROOT/'restoration_inventory.json'
    prepared = prepare(inventory)
    with connection() as conn:
        archived = conn.execute('SELECT id, payload_hash FROM restoration_records').fetchall()
        database = conn.execute('SELECT current_database() AS name').fetchone()['name']
        if archived:
            expected = {item['id']:digest(item) for item, _ in prepared}
            if {row['id']:row['payload_hash'] for row in archived} != expected:
                raise RuntimeError('Inventário arquivado diverge; revisão manual necessária')
            print('Inventário de recuperação já preservado; registros atuais mantidos.')
            return
    print(json.dumps(restore(inventory, apply=True, target_database=database), ensure_ascii=False))

if __name__ == '__main__':
    try:
        prepare_deploy()
    except Exception as error:
        print("Etapa:", "DATABASE_URL ausente" if not __import__("os").environ.get("DATABASE_URL") else "DATABASE_URL presente", flush=True)
        print("Origem:", [(frame.filename.rsplit("/",1)[-1], frame.lineno) for frame in __import__("traceback").extract_tb(error.__traceback__)], flush=True)
        print("Diagnóstico seguro:", type(error).__name__, "SQLSTATE=", getattr(error, "sqlstate", None), flush=True)
        raise SystemExit('Preparação do banco não concluída; publicação interrompida.') from None
