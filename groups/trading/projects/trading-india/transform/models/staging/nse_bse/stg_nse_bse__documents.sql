with src as (
    {{ optional_source('nse_bse', 'nse_bse_documents', {
        'document_id': 'varchar', 'snapshot_date': 'date', 'tool': 'varchar',
        'subject': 'varchar', 'payload': 'varchar'}) }}
)
select document_id, snapshot_date, tool, upper(subject) as tradingsymbol, payload
from src
