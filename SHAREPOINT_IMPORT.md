# SharePoint Excel import

## Source
The authoritative workbook is stored in the restricted Amberstone SharePoint/OneDrive location. The portal reads the workbook through Microsoft Graph and never writes back to it.

## Runtime access
- Use the Asset Portal App Service system-assigned managed identity.
- Grant the identity Microsoft Graph application permission `Sites.Selected`.
- Grant that identity **Read** access only to the SharePoint site that contains the asset workbook.
- Do not grant tenant-wide `Files.Read.All` or `Sites.Read.All` unless a separately approved requirement makes it unavoidable.
- Configure `SHAREPOINT_DRIVE_ID` and `SHAREPOINT_ITEM_ID` as protected App Service settings.
- The importer uses `DefaultAzureCredential`; no client secret or workbook sharing token is stored in source control.

## Import sequence
1. Global Administrator requests a preview.
2. The service downloads the current workbook bytes through Graph.
3. The workbook is opened read-only with cached values; only the asset worksheet is imported, not the Lists sheet.
4. Preview returns a SHA-256 fingerprint, row count, category counts, missing required serials, duplicate serial groups and unsupported categories. It does not return employee names or emails.
5. Global Administrator explicitly confirms the import using the preview fingerprint and row count.
6. The service downloads the workbook again and refuses to commit if the fingerprint or row count changed.
7. Rows are upserted by source worksheet row key. Original raw row values are preserved privately in the database for audit/reconciliation.
8. Existing assets absent from the workbook are never deleted. No destructive rebuild is performed.

## Workbook mapping
- Device Type → category
- Status → status
- Make / Model → make / model
- Configuration → technical specification
- Serial Number → serial number
- Operating System / ENCRYPTION → corresponding technical fields
- device name → device name
- User / User ID / User EMAIL → current assigned employee fields
- Site location / Team/ Designation → location / department
- Vendor name / Purchased / Expires → vendor / purchase date / warranty expiry
- Description → internal notes
- Number of Users assigned to and 1st/2nd/3rd Assigned remain preserved in the original source-row JSON until their exact historical meaning and format are validated for assignment-history migration.

## Counting and alerts
- Laptop, Desktop and Phone records count only with a non-blank serial number.
- Tablet and Printer records are serial-number exceptions.
- Missing required serials and duplicate serials appear in Global Admin reconciliation alerts.
- I/O devices are not imported from the major-asset worksheet and do not require serial numbers.
