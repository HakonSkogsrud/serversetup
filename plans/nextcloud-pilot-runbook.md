# Nextcloud personal pilot runbook

This pilot deploys Nextcloud Files, Calendar, Contacts, Notes, Text, and Nextcloud Office on a
dedicated VM. Tailscale Serve terminates HTTPS on the VM. Local Caddy routes requests to Nextcloud and EuroOffice. PostgreSQL and Redis are disposable VM state; user data,
configuration, custom applications, themes, and logical database dumps live on
`storage/nextcloud`.

## Prerequisites

Add two values of at least 16 characters to `secrets.yml` with `ansible-vault edit secrets.yml`:

```yaml
nextcloud_admin_password: replace-with-a-unique-password
nextcloud_db_password: replace-with-a-different-unique-password
```

The deployment creates `storage/nextcloud` and the Proxmox `nextcloud` directory mapping when they
do not exist. Confirm that VMID `4010` and address `10.0.0.83` are free before the first run.

## Deploy

```bash
ansible-playbook playbooks/proxmox_primary/nextcloud.yml
```

Read the shared VM hostname and policy destination:

```bash
ssh nextcloud tailscale serve status
ssh nextcloud tailscale ip -4
```

Open `https://<nextcloud-fqdn>/nextcloud/`. Log in as `nextcloud-admin`, create a separate
non-admin personal account, and use that account for all testing.

## Family access

Before cutover, run and verify the existing backup service. Enable MagicDNS and HTTPS
certificates in Tailscale. Deploy in place and update desktop, mobile and DAV clients
to the new URL. The VM uses the existing vaulted Tailscale enrollment key.

Merge the following entries into your tailnet policy. Substitute the recipient's
actual Tailscale login and the VM and router Tailscale addresses. Review existing
ACLs and grants for broader allows. Preserve your admin and service permissions.

```json
{
  "grants": [
    {"src": ["WIFE_EMAIL"], "dst": ["VM_IP"], "ip": ["tcp:443"]}
  ],
  "tests": [
    {"src": "WIFE_EMAIL", "accept": ["VM_IP:443"], "deny": ["VM_IP:22", "ROUTER_IP:443"]}
  ]
}
```

Share only the Nextcloud machine using a single-use invite. Create her ordinary
Nextcloud account. On mobile data, test login, file transfer, DAV sync and saving an
Office edit. Check SSH and router HTTPS are unreachable. Repeat after reboot.
If rebuilding the VM, verify its identity, grant destination and share again.
For rollback, revoke the share, redeploy the prior playbook and proxy configuration
in place, then restore client URLs. [Tailscale sharing](https://tailscale.com/docs/features/sharing)

## Pilot acceptance data

Before testing recovery, create all of the following:

- a file containing a unique recovery phrase
- a calendar and event
- a contact
- a note

Run an on-demand backup and inspect its result:

```bash
ssh nextcloud sudo systemctl start nextcloud-backup.service
ssh nextcloud sudo systemctl status nextcloud-backup.service
```

## Destructive rebuild test

The recreate flow backs up the database, validates the dump and persistent config, stops the stack,
creates a ZFS snapshot, and only then permits VM destruction:

```bash
ansible-playbook playbooks/proxmox_primary/nextcloud.yml -e force_recreate=true
```

After rebuilding, verify that the file, event, contact, and note remain present and editable. Also
verify `Settings -> Administration -> Overview`, background-job status, WebDAV, and mobile CalDAV.
Do not consider the pilot successful until this rebuild has completed without manual data repair.
