# Owner shortcut trial

Test the [App info overlay](owner-settings.md) with synthetic permission requests. The existing contact picker client requests no contact permissions, so it cannot exercise these rows. The three new fixtures contain only a binary manifest and a resource table. Each targets Android 16, has no shared UID, executable code, components, network permission or backup, and has no launcher icon.

## Offline check

From the repository root with `ANDROID` set to the frozen LineageOS checkout on Linux, run

```sh
python3 -IB scripts/privacy/owner-trial/fixtures.py "$ANDROID"
```

This verifies the frozen SDK jar and AAPT2 hashes, builds all three APKs privately, inspects each compiled manifest and ZIP, then discards them. To keep unsigned copies and readable manifests outside the repository, run

```sh
work=$(mktemp -d)
python3 -IB scripts/privacy/owner-trial/fixtures.py "$ANDROID" --out "$work/fixtures"
```

The destination must be new. APKs are unsigned and cannot be installed as generated. No keys, ADB or device are needed for these checks.

## Later on a disposable test build

Use an isolated Android 16 Owner with the overlay installed, no accounts, no contacts and only two distinct synthetic pictures in local media. Keep the picker away from personal and cloud libraries. After independent review and approval use a disposable test signer and install the fixtures as ordinary fresh apps without pregranting permissions. Never use the platform or ROM key. Stop if any package already exists. All names start with `org.redmagicworkstation.ownertrial.` followed by the variant below.

Open **Settings → Apps → See all apps → Tiro trial both**. Test each shortcut without changing anything first. Verify the group title and app label, then press Back. Expect the same App info page, both denial summaries and unchanged stock Permissions. A missing shortcut is a failure for a requested group. Before granting anything, the Contacts row should warn about edits and deletions on **both** and **write** only. After granting write access the summary should report the grant and drop that warning. Denying it again should restore the warning.

| Variant | Manual change then Back | Expected App info |
| --- | --- | --- |
| both | Allow Contacts | Read and write granted. Media stays denied. |
| read | Allow Contacts | Read grant only. No photo row. |
| write | Allow Contacts | Write grant only. No photo row. |
| both | In Photos and videos choose selected access and pick one synthetic image | Selected media permission granted if only the selected bit is set. Contacts unchanged. |
| both | Choose all photos and videos | Image or video grant reported with a reminder to check access level. |
| all | Deny all requested groups again | Initial denial summaries immediately after Back and after reopening App info. |

If a choice is unavailable, note that case as untested. Never infer a full grant from an apparent image or video permission. Verify each app independently in the stock Permissions page. The read and write variants request different bits because the stock UI normally changes Contacts as a group. These trials exercise summaries and navigation only. They cannot establish provider access, count selections, or test an Internet-enabled app's VPN controls. Remove only the synthetic fixtures and pictures after the trial or discard the disposable build.

**Status** — The three offline builds passed, including a separate byte-for-byte rebuild, private output permissions and refusal to overwrite. The [isolated Android 16 run](owner-avd.md) exercised actual grant changes and selected-media behavior. The [LineageOS trial](owner-spa.md) verified all four permission shortcuts on the phone while leaving all grants denied. The full matrix above remains open.
