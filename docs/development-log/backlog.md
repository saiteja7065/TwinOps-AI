# Backend backlog

Defects and limits that the owner has deferred, each with what has to happen before it matters. The [finding record](gate-a-findings.md) lists what is already settled.

| ID | Subject | Must be resolved before |
| --- | --- | --- |
| [B6-01](#b6-01--a-total-meter-cannot-be-replaced) | A total meter cannot be replaced | Any dataset in which a meter changes |
| [B6-02](#b6-02--comparing-an-hour-that-a-clock-change-removed-or-repeated) | Comparing an hour that a clock change removed or repeated | Any campus in a zone with clock changes |
| [B6-03](#b6-03--the-building-list-of-the-overview-has-no-limit) | The building list of the overview has no limit | Any campus with many buildings |

Codex reported all three at Gate B on `cf87295`, each as P2. **The owner approved these deferrals on 22 December 2026.** The synthetic dataset has none of the three situations: no meter is replaced, both campuses use Indian time, and each has four buildings. Moving to R0.2 or loading a real dataset does not lift a deferral by itself. Check this list first.

[B5-05](R0.1B.7.md#b5-05-a-restored-database-was-refused), a restored database that was refused, is corrected in R0.1B.7 and waits for Codex's independent check.

## B6-01 · A total meter cannot be replaced

**Limit.** A building can have one total stream for energy and one for demand, archived ones included. The index `uq_meters_one_total` rejects a second. If the only one is archived, the overview leaves its readings out and reports `unmetered_building`.

**Risk.** Nobody can record that a meter was exchanged, so past use would vanish from the totals. The gap is reported, and nothing is counted twice.

**Affected.** Table `meters`, and the overview's totals, demand, peak, cost and shares.

**Accept a solution when:**

- [ ] A decision says whether a stream outlives its device, or each device has dates from and to
- [ ] A window that spans the exchange includes the readings of both devices, and no hour twice
- [ ] Two streams that overlap in time are rejected by the database
- [ ] An hour without any device still counts as missing

## B6-02 · Comparing an hour that a clock change removed or repeated

**Limit.** The last hour's demand is compared with the same local hour one period earlier. In Berlin, 02:00 did not exist on 29 March 2026, so 03:00 is used. If the earlier hour happened twice, the first is used. Neither is reported.

**Risk.** One comparison of demand can use a neighbouring hour. Totals, charts and costs are not affected, because their windows are built correctly for days of 23 and 25 hours.

**Affected.** `latest_demand` and its comparison for 7 and 30 days, in zones with clock changes. India has none.

**Accept a solution when:**

- [ ] An hour that never existed gives no comparison, with a reason
- [ ] A written rule says which of two repeated hours is used
- [ ] Tests cover both changes in Europe/Berlin and one zone west of UTC

## B6-03 · The building list of the overview has no limit

**Limit.** The overview returns one entry for each building of the campus. The number of SQL statements is fixed, but the size of the response is not.

**Risk.** A campus with hundreds of buildings gives a large and slow response. With four buildings it is at most 25 KB.

**Affected.** `GET /campuses/{campus_id}/energy/overview` without `building_id`.

**Accept a solution when:**

- [ ] The list has a documented limit, or its own endpoint with pages
- [ ] Totals, peak and shares still cover all buildings, not only those listed
- [ ] The response says when buildings were left out
- [ ] The benchmark is repeated with the largest supported campus
