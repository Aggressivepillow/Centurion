# Individual privacy dashboard

Bulk enrollment CI passed at 2d0aa54 (49454938064, 49454938061, 49454938046). Reports / Profile dashboard now projects the selected profile's local report, discovery coverage and due email counts, with four summary metrics, prioritized work suggestions and detailed counts. No overall privacy risk score or deletion percentage. A consenting adult representative profile is restricted to authorized local history and case counts; unknown metrics are explicitly unknown, not zero. Legacy unattributed records are excluded. Refresh clears previous values before rechecking authorization and reading local data. This is an operator view, not separate user access control. Existing report functions may initialize local schema tables; no external actions or request state transitions. The snapshot reads multiple local stores and is not a transactional cross-store snapshot. New synthetic regression cases and desktop UI await CI; real Windows walkthrough remains outstanding.

## Consolidated progress overview

New selected-profile dashboard tab displays explicit local counts and denominators for directory maturity, eligible discovery, review freshness, observed listing states, email completion claims and due reviews, post-claim follow-up, custom URL tracker rows and overlaps, account cases and breach remediation. No aggregate deletion percentage or calibrated risk score. Tracker rows overlap; denominator is local to each metric. Verified backend deletion count remains zero and actual total unknown. Local-only representative scope receives historical counts and an explicit unavailable row, not self-only zeros. Inconsistent denominators fail closed; all panels and tables clear before refresh or on failure. No network, new store, external action or raw URL in the report. Multi-store reads are not globally atomic. Synthetic CI pending.

## Selected person reports

In Identity vault, open Consent overview and choose Selected person report, or select a profile
and open Reports > Profile dashboard. The report stays local. Grant history permission and
adult case permission separately only when the adult has consented. Withdrawal removes access.
The open report rechecks permissions every 30 seconds and clears the display on a change.

90-day activity uses six 15-day UTC intervals. Counts are events and can include repeated observations.
The timeline lists retained events by source. A self profile uses up to 500 recent timeline events plus
provider history. Family profiles show their latest case and inspection reports and provider history.
Claims and subject reports never count as independently observed absence. Unassigned global forms
are excluded. Brokers and deadlines lists local review dates rather than statutory deadlines.
