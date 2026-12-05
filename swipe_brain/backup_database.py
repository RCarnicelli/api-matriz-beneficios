"""Create a private logical backup using pg_dump. No credential in command arguments."""
import argparse
import os
from pathlib import Path
import subprocess
from psycopg.conninfo import conninfo_to_dict


def backup(destination):
    destination = Path(destination)
    if not os.environ.get('DATABASE_URL'):
        raise ValueError('DATABASE_URL não configurada')
    # pg_dump does not expand a connection URI supplied via PGDATABASE on all
    # versions. Pass libpq parameters separately, without secrets in argv.
    parameters = conninfo_to_dict(os.environ['DATABASE_URL'])
    names = {'dbname':'PGDATABASE', 'host':'PGHOST', 'hostaddr':'PGHOSTADDR',
             'port':'PGPORT', 'user':'PGUSER', 'password':'PGPASSWORD',
             'sslmode':'PGSSLMODE', 'sslrootcert':'PGSSLROOTCERT',
             'sslcert':'PGSSLCERT', 'sslkey':'PGSSLKEY', 'options':'PGOPTIONS',
             'channel_binding':'PGCHANNELBINDING', 'service':'PGSERVICE',
             'application_name':'PGAPPNAME', 'connect_timeout':'PGCONNECT_TIMEOUT'}
    if set(parameters) - set(names):
        raise ValueError('Parâmetro de conexão não suportado pelo backup')
    environment = {k:v for k,v in os.environ.items() if k not in names.values()}
    environment.update({names[k]:v for k,v in parameters.items()})
    environment['PGCONNECT_TIMEOUT'] = '10'
    # Exclusive creation avoids overwriting an existing backup.
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as output:
            subprocess.run(['pg_dump', '--format=custom', '--no-owner', '--no-acl'],
                           stdout=output, stderr=subprocess.PIPE, env=environment, check=True)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination')
    try:
        print(backup(parser.parse_args().destination))
    except Exception:
        raise SystemExit('Backup não concluído. Confira destino, pg_dump e acesso ao banco.') from None
