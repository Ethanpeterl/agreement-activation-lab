select account_id
from {{ ref('account_mart') }}
where activated > sent or sent > draft
