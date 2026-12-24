# Legacy Portal Migration and Cutover

## Guardrails
The existing portal remains the production system until the replacement has passed acceptance. No live records, Firestore collections, workbook contents, Cloudflare worker settings or production rules are changed as part of development.

## Work sequence
1. Inventory the complete legacy source, integrations, collections, data fields and workflows.
2. Inspect live Firebase authentication, Firestore rules, Cloudflare relay configuration and SharePoint/Excel permissions with authorised access.
3. Export all production asset records, assignment history, change logs, sync issues, resolved issues, backups and relevant metadata.
4. Preserve an immutable, access-restricted source export and record export counts/checksums.
5. Profile and reconcile identifiers, duplicate records, missing IDs, categories, statuses, holders, dates, history and Excel row mappings.
6. Define and version the SQL schema and repeatable import process.
7. Import into a non-production database first. Produce row-level reject reports; never silently discard unresolved rows.
8. Reconcile source and target counts, key fields, history and totals. Obtain owner sign-off.
9. Test all workflows and permissions with Global Administrator, HR, GM and unauthorised test identities.
10. Run a controlled parallel-validation period.
11. Take a final production backup and delta export, schedule cutover, validate health and access, and retain rollback instructions.
12. Retire the legacy portal only after explicit acceptance and an agreed retention period.

## Destructive operations
Any rebuild-from-Excel or bulk replacement must include preview, impact summary, backup confirmation, explicit administrator confirmation, transaction/rollback support and an immutable audit record.

## Not yet completed
- No live Firebase or Cloudflare configuration has been inspected in this development session.
- No production dataset has been exported or imported.
- No Azure resources have been provisioned or modified.
- No cutover has occurred.
