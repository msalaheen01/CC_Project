# Intake template v1.0

The approved [local original](templates/Constituent_Intake_Form.pdf) is a byte-for-byte copy of the supplied Downloads file. The original SHA-256 is recorded in [the definition](templates/intake-v1.json). The blank includes an embedded Content Credentials object. Keep the original unchanged and local. Its exact filename is ignored by Git. On another machine obtain the owner's original, place it at that link and compare the hash. Do not substitute a reconstructed page. The presence of metadata does not authenticate a submitted scan.

Poppler rendered one upright Letter page, 612 by 792 points. PDF text and vector inspection confirmed two gray section bars, fourteen short writing rules, five description lines, three requested-assistance lines and six independent checkboxes. There are no interactive form widgets. The City / State label uses one writing line. Contact preference is free text. There is no separate signature field.

The 22 entries are 16 writing regions and six marks. Coordinates are points from the upper left, x right, y down, in upright page 1. For registered raster width W and height H, scale x by W/612 and y by H/792, floor minima, ceil maxima and clip to the page. At 300 dpi the page is 2550 by 3300 pixels. Store the inverse geometric transform privately for review. The bars, printed squares and rule positions are measured. Margins in box are provisional. Compare each crop to the original, including tails below rules. An overlap, cut stroke, unexpected scale or missing anchor requires expansion with manual inspection or abstention. Never treat a failed crop as a blank.

## Proposed mapping to [Django records](../../backend/cases/models.py)

| Region | Staff-confirmed destination | Rule or gap |
|---|---|---|
| intake_date | Intake metadata | Preserve written date and interpretation. Case.opened_at is server-controlled. A separate paper date needs an approved field if retained. |
| staff_member | Intake metadata, optional verified StaffProfile reference | Handwriting cannot authenticate a user or assign work. created_by remains the signed-in actor. |
| first_name and last_name | Constituent.first_name and last_name | Required by current intake. Preserve spacing, accents and case. No inference from email. |
| telephone | ConstituentContact with contact_type phone and value | No added digits, country code or inferred extension. Missing means no new contact. |
| email | ConstituentContact with contact_type email and value | Preserve local part. Never repair a domain automatically. |
| street_address | ConstituentAddress.address_line_1 | Residence does not imply Case.issue_location. |
| apartment | ConstituentAddress.address_line_2 | Preserve letters, zeros and punctuation. Never assume a unit. |
| city_state | ConstituentAddress.city and state | Show both parts after staff confirms the split. Keep raw text in the short-lived draft. |
| zip_code | ConstituentAddress.postal_code | String, including leading zeros. No address lookup. Staff supplies valid_from separately. |
| preferred_language | Constituent.preferred_language | Required. Do not default from handwriting or browser locale. |
| contact_preference | Proposed explicit preference | is_primary selects a contact, not permission or channel preference. Needs a separate field for durable storage. |
| category_housing, category_benefits, category_public_safety, category_transportation, category_sanitation, category_other | One confirmed active CaseCategory for Case.category | Preserve all marks, including none or several. Match to the local catalog explicitly. Multiple durable categories need an approved relationship. Never choose the first automatically. |
| issue_description | Case.description | Preserve line order. Staff supplies Case.title and reviews priority separately. |
| requested_assistance | Proposed separate field or labeled paragraph in Case.description | Preview a lossless combined description if approved. No implicit task or promise. |
| agency_reference | Proposed agency-specific reference | An optional string, never the internal case number. CaseAgency has no reference field. Staff must verify agency and case independently. |
| staff_initials | Proposed intake provenance | Preserve only if justified. Never a signature, approval, access grant or substitute for the actor. |

No migration is warranted for this design. A future persistent intake would need a scoped draft and confirmed submission ID if resumability or durable replay protection is required. Prefer one minimal intake metadata record over repurposing CARE evidence. Until retention and mapping are approved, unresolved fields stay in review and prevent a lossy submission. Existing required fields absent on the form are staff decisions. Do not alter an existing person's details as a side effect of adding a case.

Version the blank hash and geometry together. A different source revision requires new measurements, owner sign-off, regression crops and a new template ID. An incoming photo must match visible layout and anchors, not the file hash. Validate labels as well as geometry so an unrelated form cannot pass on page shape alone.
