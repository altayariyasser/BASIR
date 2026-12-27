import sys
import uvicorn
from . import config

if config.HOST not in ('127.0.0.1', 'localhost', '::1'):
    sys.exit('BASIR only listens on this computer. Browsers also refuse camera access on plain HTTP from other machines. See RUNBOOK.md, "Phone as camera".')
print(f'\n  BASIR        http://{config.HOST}:{config.PORT}\n  Supervisor   http://{config.HOST}:{config.PORT}/supervisor' + (f'\n  Supervisor PIN for this run: {config.PIN}' if config.PIN_GENERATED else '') + '\n', flush=True)
uvicorn.run('basir.server:api', host=config.HOST, port=config.PORT, log_level='warning', ws_max_size=3_100_000)
