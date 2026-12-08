-- gets patient's most recent completed visit. this joins the visit with its provider, department, and summary
SELECT
  a.id,
  a.starts_at,
  a.visit_type,
  a.location,
  pr.full_name AS provider_name,
  pr.role AS provider_role,
  pr.specialty AS provider_specialty,
  d.name AS department_name,
  vs.reason AS visit_reason,
  vs.summary,
  vs.instructions,
  vs.medication_changes,
  vs.follow_up_plan
FROM appointments a
JOIN visit_summaries vs ON vs.appointment_id = a.id
JOIN providers pr ON pr.id = a.provider_id
JOIN departments d ON d.id = pr.department_id
WHERE a.patient_id = ?
  AND a.status = 'completed'
ORDER BY a.starts_at DESC
LIMIT 1;

-- find patient's next scheduled appointment. cancelled and past appointments are left out
SELECT
  a.id,
  a.starts_at,
  a.visit_type,
  a.location,
  a.reason,
  a.status,
  a.check_in_status,
  a.prep_notes,
  pr.full_name AS provider_name,
  d.name AS department_name
FROM appointments a
JOIN providers pr ON pr.id = a.provider_id
JOIN departments d ON d.id = pr.department_id
WHERE a.patient_id = ?
  AND a.status = 'scheduled'
  AND a.starts_at > (SELECT datetime('now', 'localtime'))
ORDER BY a.starts_at ASC
LIMIT 1;

-- get dashboard counts for one patient. these counts come from the care overview view
SELECT
  patient_id,
  patient_name,
  open_task_count,
  overdue_task_count,
  unread_message_count,
  new_result_count,
  active_referral_count,
  refill_due_count,
  open_notification_count
FROM care_overview_view
WHERE patient_id = ?;

-- count the patient's open tasks by priority
SELECT priority, COUNT(*) AS task_count
FROM follow_up_tasks
WHERE patient_id = ? AND status = 'open'
GROUP BY priority
ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END;

-- show medications together with refill and provider info
SELECT
  m.name,
  m.dosage,
  m.frequency,
  m.status AS medication_status,
  pr.pharmacy,
  pr.refills_remaining,
  pr.last_filled_at,
  pr.next_refill_at,
  pr.status AS refill_status,
  pv.full_name AS provider_name
FROM medications m
LEFT JOIN prescriptions pr ON pr.medication_id = m.id
LEFT JOIN providers pv ON pv.id = pr.provider_id
WHERE m.patient_id = ?
ORDER BY CASE m.status WHEN 'active' THEN 0 WHEN 'paused' THEN 1 ELSE 2 END, m.name;

-- review test result and update its related notification. 
-- these statements run in one transaction and if one step fails, the database should roll back the changes
UPDATE test_results
SET status = 'reviewed', reviewed_at = datetime('now', 'localtime')
WHERE id = ? AND status = 'new';

UPDATE notifications
SET status = 'dismissed', dismissed_at = datetime('now', 'localtime')
WHERE source_type = 'test_result' AND source_id = ? AND status = 'open';

INSERT INTO follow_up_tasks (
  patient_id, title, details, task_type, due_at, status, priority
) VALUES (
  ?, ?, ?, 'result_follow_up', date('now', 'localtime', '+7 days'), 'open', 'normal'
);

-- list patient's yearly reminders. overdue and due-soon flags are worked out in the query
SELECT
  yr.*,
  m.name AS medication_name,
  CASE
    WHEN yr.status = 'active' AND date(yr.next_due_at) < date('now', 'localtime') THEN 1
    ELSE 0
  END AS is_overdue,
  CASE
    WHEN yr.status = 'active' AND date(yr.next_due_at) <= date('now', 'localtime', '+30 days') THEN 1
    ELSE 0
  END AS is_due_soon
FROM yearly_reminders yr
LEFT JOIN medications m ON m.id = yr.medication_id
WHERE yr.patient_id = ?
ORDER BY CASE yr.status WHEN 'active' THEN 0 ELSE 1 END, yr.next_due_at;

-- mark a yearly reminder done. the next due date moves forward one year,
-- or to one year from today if the reminder was overdue
UPDATE yearly_reminders
SET last_done_at = date('now', 'localtime'),
    next_due_at = CASE
      WHEN date(next_due_at) < date('now', 'localtime') THEN date('now', 'localtime', '+1 year')
      ELSE date(next_due_at, '+1 year')
    END
WHERE id = ? AND status = 'active';

-- upcoming scheduled appointments used for the calendar download
SELECT a.*, pr.full_name AS provider_name, pr.role AS provider_role, d.name AS department_name
FROM appointments a
JOIN providers pr ON pr.id = a.provider_id
JOIN departments d ON d.id = pr.department_id
WHERE a.patient_id = ?
  AND a.status = 'scheduled'
  AND a.starts_at > datetime('now', 'localtime')
ORDER BY a.starts_at;

-- family profiles on a user's account, with each person's counts from the overview view
SELECT
  fp.id AS profile_id,
  fp.relationship,
  p.first_name || ' ' || p.last_name AS family_member,
  p.dob,
  v.open_task_count,
  v.unread_message_count,
  v.next_appointment_at
FROM family_profiles fp
JOIN patients p ON p.id = fp.patient_id
JOIN care_overview_view v ON v.patient_id = p.id
WHERE fp.user_id = ?
ORDER BY p.dob DESC;

-- every patient a user may open: their own record plus their family profiles
SELECT patient_id FROM users WHERE id = ?
UNION
SELECT patient_id FROM family_profiles WHERE user_id = ?;
