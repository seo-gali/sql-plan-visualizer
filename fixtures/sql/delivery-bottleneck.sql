-- [물류] 구간·운송사별 지연율을 같은 구간 평균과 비교하고, 지연 화물이 가장 오래 머문 거점을 찾는다.
-- 구조: 같은 테이블 3회 JOIN(출발·도착·병목 거점), 다단계 CTE, 구간 단위 윈도 집계
WITH delivered AS (
    SELECT
        sp.shipment_id,
        sp.carrier_id,
        sp.origin_hub_id,
        sp.dest_hub_id,
        sp.freight_cost,
        CASE WHEN sp.delivered_at > sp.promised_at THEN 1 ELSE 0 END AS is_late
    FROM lgs.shipments AS sp
    WHERE sp.promised_at >= TIMESTAMP '2026-07-01 00:00:00'
      AND sp.promised_at < TIMESTAMP '2026-10-01 00:00:00'
      AND sp.delivered_at IS NOT NULL
),
lane AS (
    SELECT
        d.origin_hub_id,
        d.dest_hub_id,
        d.carrier_id,
        COUNT(*) AS shipments,
        SUM(d.is_late) AS late_shipments,
        AVG(d.freight_cost) AS avg_cost,
        SUM(SUM(d.is_late)) OVER (PARTITION BY d.origin_hub_id, d.dest_hub_id) AS lane_late,
        SUM(COUNT(*)) OVER (PARTITION BY d.origin_hub_id, d.dest_hub_id) AS lane_shipments
    FROM delivered AS d
    GROUP BY d.origin_hub_id, d.dest_hub_id, d.carrier_id
),
dwell AS (
    SELECT
        d.origin_hub_id,
        d.dest_hub_id,
        d.carrier_id,
        st.hub_id,
        COUNT(*) OVER (
            PARTITION BY d.shipment_id
            ORDER BY st.departed_at - st.arrived_at DESC, st.stop_no
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS dwell_rank
    FROM delivered AS d
    JOIN lgs.stops AS st ON st.shipment_id = d.shipment_id
    WHERE d.is_late = 1
),
bottleneck AS (
    SELECT
        w.origin_hub_id,
        w.dest_hub_id,
        w.carrier_id,
        w.hub_id,
        COUNT(*) AS longest_dwell_count,
        COUNT(*) OVER (
            PARTITION BY w.origin_hub_id, w.dest_hub_id, w.carrier_id
            ORDER BY COUNT(*) DESC, w.hub_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS hub_rank
    FROM dwell AS w
    WHERE w.dwell_rank = 1
    GROUP BY w.origin_hub_id, w.dest_hub_id, w.carrier_id, w.hub_id
)
SELECT
    oh.hub_name AS origin,
    dh.hub_name AS destination,
    cr.carrier_name,
    l.shipments,
    ROUND(100.0 * l.late_shipments / l.shipments, 1) AS late_pct,
    ROUND(100.0 * l.lane_late / l.lane_shipments, 1) AS lane_late_pct,
    ROUND(l.avg_cost, 0) AS avg_cost,
    bh.hub_name AS bottleneck_hub,
    bn.longest_dwell_count
FROM lane AS l
JOIN lgs.hubs AS oh ON oh.hub_id = l.origin_hub_id
JOIN lgs.hubs AS dh ON dh.hub_id = l.dest_hub_id
JOIN lgs.carriers AS cr ON cr.carrier_id = l.carrier_id
LEFT JOIN bottleneck AS bn
    ON bn.origin_hub_id = l.origin_hub_id
   AND bn.dest_hub_id = l.dest_hub_id
   AND bn.carrier_id = l.carrier_id
   AND bn.hub_rank = 1
LEFT JOIN lgs.hubs AS bh ON bh.hub_id = bn.hub_id
WHERE l.shipments >= 20
  AND l.late_shipments * l.lane_shipments > l.lane_late * l.shipments
ORDER BY 1.0 * l.late_shipments / l.shipments DESC, l.shipments DESC, oh.hub_id, dh.hub_id, cr.carrier_id
LIMIT 30;
