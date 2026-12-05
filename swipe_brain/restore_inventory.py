"""Restore documented records without crawling, classification or embeddings.

Default: offline plan only. Apply explicitly to a named database after init_db.py.
Existing differing data aborts the transaction instead of being overwritten.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from taxonomy import validate_taxonomy

FIELDS = ('id', 'category', 'title', 'description', 'framework', 'objective',
          'emotion', 'tone', 'hook', 'mechanism', 'cta', 'why_it_works',
          'adaptation', 'when_to_use', 'tags', 'source_url', 'source_name',
          'raw_content', 'taxonomy', 'recovery_status')
ARRAYS = ('objective', 'emotion', 'tone', 'tags')
STATUSES = {'campos_principais', 'parcial_com_fonte', 'somente_snapshot_taxonomia'}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def prepare(path):
    data = json.loads(Path(path).read_text())
    records = data.get('registros')
    if not isinstance(records, list) or not records:
        raise ValueError('Inventário vazio ou inválido')
    seen, urls, prepared = set(), set(), []
    for item in records:
        row = item['registro_preservado']
        rid, status = item['id'], item['nivel_recuperacao']
        if not isinstance(rid, str) or not rid.strip() or rid != row.get('id') or rid in seen:
            raise ValueError('ID vazio, divergente ou repetido')
        seen.add(rid)
        if status not in STATUSES or not item.get('fontes'):
            raise ValueError('Proveniência ou nível de recuperação inválido')
        validate_taxonomy(row.get('taxonomy'))
        active = status != 'somente_snapshot_taxonomia'
        clean = {field: row.get(field) for field in FIELDS}
        clean['recovery_status'] = status
        for field in ARRAYS:
            value = clean[field]
            if value is not None and (not isinstance(value, list) or
                                      any(not isinstance(v, str) for v in value)):
                raise ValueError('Campo de lista inválido: ' + rid)
            clean[field] = value or []
        if active:
            if any(not isinstance(clean[k], str) or not clean[k].strip()
                   for k in ('category', 'title')):
                raise ValueError('Registro consultável sem título/categoria')
            url = clean['source_url']
            if row['taxonomy']['attributes']['record_type']['value'] == 'real_piece':
                from urllib.parse import urlsplit
                parsed = urlsplit(url or '')
                if parsed.scheme not in ('http', 'https') or not parsed.hostname:
                    raise ValueError('Peça real sem fonte: ' + rid)
            if url:
                if url in urls:
                    raise ValueError('Fonte repetida exige revisão: ' + rid)
                urls.add(url)
        prepared.append((item, clean if active else None))
    if data.get('total_ids') != len(prepared):
        raise ValueError('Contagem do inventário divergente')
    return prepared


def restore(path, *, apply=False, target_database=None):
    prepared = prepare(path)
    result = {'total_documentado': len(prepared),
              'consultaveis': sum(row is not None for _, row in prepared),
              'quarentena': sum(row is None for _, row in prepared),
              'inseridos': 0, 'existentes': 0, 'chamadas_pagas': 0, 'aplicado': False}
    if not apply:
        return result
    if not target_database or not os.environ.get('DATABASE_URL'):
        raise ValueError('Aplicação exige DATABASE_URL e nome explícito do banco de destino')
    with psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row,
                         connect_timeout=10, options='-c statement_timeout=30000 -c lock_timeout=10000') as conn:
        with conn.cursor() as cur:
            if cur.execute('SELECT current_database() AS name').fetchone()['name'] != target_database:
                raise ValueError('O banco conectado difere do destino informado')
            cur.execute('SELECT pg_advisory_xact_lock(741281021)')
            for item, row in prepared:
                rid, payload_hash = item['id'], digest(item)
                archived = cur.execute('SELECT payload_hash FROM restoration_records WHERE id=%s', (rid,)).fetchone()
                if archived and archived['payload_hash'] != payload_hash:
                    raise ValueError('Inventário alterado; revisar ID ' + rid)
                if row is not None:
                    query = sql.SQL('SELECT {} FROM swipes WHERE id=%s').format(
                        sql.SQL(', ').join(map(sql.Identifier, FIELDS)))
                    existing = cur.execute(query, (rid,)).fetchone()
                    if existing is not None:
                        if dict(existing) != row:
                            raise ValueError('Registro existente difere; nenhuma sobrescrita: ' + rid)
                        result['existentes'] += 1
                    else:
                        columns = FIELDS + ('embedding_dirty',)
                        values = [Jsonb(row[k]) if k == 'taxonomy' else row[k] for k in FIELDS] + [True]
                        cur.execute(sql.SQL('INSERT INTO swipes ({}) VALUES ({})').format(
                            sql.SQL(', ').join(map(sql.Identifier, columns)),
                            sql.SQL(', ').join(sql.Placeholder() for _ in columns)), values)
                        result['inseridos'] += 1
                if not archived:
                    cur.execute('''INSERT INTO restoration_records(id,payload,payload_hash,recovery_status)
                                   VALUES (%s,%s,%s,%s)''',
                                (rid, Jsonb(item), payload_hash, item['nivel_recuperacao']))
    result['aplicado'] = True
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--target-database')
    args = parser.parse_args()
    try:
        print(json.dumps(restore(args.inventory, apply=args.apply,
                                 target_database=args.target_database), ensure_ascii=False, indent=2))
    except ValueError as error:
        raise SystemExit(str(error)) from None
    except Exception:
        raise SystemExit('Restauração não concluída; transação revertida. Verifique configuração, schema e acesso ao banco.') from None
