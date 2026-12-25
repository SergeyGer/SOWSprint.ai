# Phase 5.10 — Revision 5 evidence diff (Phase 5.10A)

Changes relative to the preserved Phase 5.9 Revision 5 candidate. Only evidence/citation text and compliance notes change; no commercial term changes.

| Clause | Phase 5.9 body | Phase 5.10 body |
|---|---|---|
| 13 | changed (see unified diff) | changed (see unified diff) |
| 14 | changed (see unified diff) | changed (see unified diff) |
| 24 | changed (see unified diff) | changed (see unified diff) |

## Clause 13

```diff
--- phase5.9 clause 13
+++ phase5.10 clause 13
@@ -6,7 +6,7 @@
 
 13.4 Usage data. Usage events use pseudonymous identifiers. Adoption is reported only as distinct-active-user counts per site and in total, with no user-level rows.
 
-13.5 Works council gate. The Vendor shall not enable the collection of usage analytics in production until the Customer provides either:
+13.5 Works council gate. Section 87(1) No. 6 of the German Works Constitution Act (BetrVG) provides for works-council co-determination in the introduction and use of technical devices intended to monitor employee behaviour or performance. This clause records the gate; it does not determine whether the Customer has a works council or whether consultation is required. The Vendor shall not enable the collection of usage analytics in production until the Customer provides either:
 (a) documented evidence of consultation with the Works Council (Betriebsrat); or
 (b) a recorded decision that such consultation is not required.
 
```

## Clause 14

```diff
--- phase5.9 clause 14
+++ phase5.10 clause 14
@@ -1,4 +1,4 @@
-14.1 Records of processing register (story GDPR-1). The Vendor shall deliver the register. It shall cover each of the following processing activities:
+14.1 Records of processing register (story GDPR-1). The Vendor shall deliver the register. The register shall contain the information required by Article 30 GDPR for a record of processing activities, including, where applicable, the processor's record under Article 30(2). It shall cover each of the following processing activities:
 (a) the Salesforce sync;
 (b) SAP ingestion;
 (c) audit logging;
@@ -13,7 +13,7 @@
 (c) backups expire within a maximum of 35 days; and
 (d) the procedure document defines the one-month response deadline, the conditions for extending it by two further months for complex requests with notice to the data subject, the identity verification steps, the owner (the Customer DPO, with execution by a user holding the admin role) and the escalation path to the Steering Committee.
 
-14.3 Retention (story GDPR-3). The Vendor shall deliver a retention schedule. It shall state a retention period, rationale and deletion method for each of the following data categories:
+14.3 Retention (story GDPR-3). The Vendor shall deliver a retention schedule. The schedule shall implement the storage-limitation principle in Article 5(1)(e) GDPR, and the Vendor shall be able to demonstrate compliance as required by Article 5(2). It shall state a retention period, rationale and deletion method for each of the following data categories:
 (a) accounts;
 (b) shipment events;
 (c) metrics;
```

## Clause 24

```diff
--- phase5.9 clause 24
+++ phase5.10 clause 24
@@ -1,4 +1,4 @@
-24.1 Governing law. This SOW and any non-contractual obligations arising from it are governed by the laws of the Federal Republic of Germany. The UN Convention on Contracts for the International Sale of Goods (CISG) is excluded.
+24.1 Governing law. This SOW and any non-contractual obligations arising from it are governed by the laws of the Federal Republic of Germany. The choice is made under Article 3 of Regulation (EC) No 593/2008 (Rome I), subject to its mandatory-law provisions. The UN Convention on Contracts for the International Sale of Goods (CISG) is excluded.
 
 24.2 Jurisdiction. The courts of Berlin, Germany have exclusive jurisdiction over any dispute arising from this SOW.
 
```

## Citations added

- Clause 13: a5ab3e6a21a9, 07bdfc169549
- Clause 14: 05e36d25a557, 6e5c7f490885, a2d166a95eac, 49e22972b02c
- Clause 24: 765e0c89b465

## Compliance notes updated

- note 0
- note 1
- note 2
- note 3
- note 8
- note 10
- note 11
