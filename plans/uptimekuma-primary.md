# Uptime Kuma on primary Proxmox

Use **Actions → Uptime Kuma** on `main`. Pick one operation. For changes,
type its name to confirm. The workflow runs the matching Ansible tag.
The general homelab workflow rebuilds other VMs. Keep it out of the migration.

## Routine maintenance

- **verify** checks the guest, backup timer, Docker health and UI from services.
- **backup** installs the daily 02:30 UTC job and runs it without a test ping.
  It dumps live MariaDB, checks archive contents and imports into an isolated
  container before publishing. Keep seven UTC dates. Check the last run in
  `journalctl -u uptimekuma_backup.service`. The dedicated archives are in
  `/mnt/storage/smb/uptimekuma-vm`. The shared host uses `uptimekuma` instead.
- **update** runs a backup before applying the selected image. Review monthly.
  An image change restarts Kuma. No recurring VM reboot or Docker update.
  Arrange guest OS patching separately. Primary host outages affect monitoring.

The [Kuma role](../roles/uptimekuma/) owns backups, recovery and Compose.
For recovery use its `restore.yml` on an empty data path with a v1 archive and
the matching image digest. Older raw database archives need separate recovery.
Keep the original VM data until its replacement has been verified.

## One-time move

1. Reserve `KUMA_VM_ID` and `KUMA_VM_IP` in the 10.0.0.0/24 LAN and set them
   as GitHub repository variables. Set `KUMA_ACTIVE=services`. Use existing
   runner SSH and Vault secrets. Put independently verified host keys for all
   affected hosts in the multiline `KUMA_KNOWN_HOSTS` secret.
2. **preflight** checks the VM reservation and reports the source image.
   Save that exact reference as `KUMA_IMAGE`. Set `KUMA_ALLOWED_SOURCES` to
   comma-separated IPv4 CIDRs covering services, administrators and all senders.
   Include the actual routed source for backupserver. Run **backup**.
3. **provision** creates a fresh 2-core, 2 GiB, 20G AlmaLinux VM. Add its
   verified SSH key. **stage** bootstraps it with one initial reboot, Docker
   and the primary VirtioFS share. It leaves Kuma offline.
4. Choose a quiet window and freeze configuration changes. Set
   `KUMA_ACTIVE=handoff` to block bulk deployments. **migrate** takes a fresh
   backup, installs ingress rules, imports the database and drains the old
   updater before stopping the source. It starts the new instance, verifies
   health and switches push URLs. Events after the snapshot can be missed.
5. Check the UI, history, notification settings and real incoming heartbeats.
   **senders** retries URL changes without executing jobs. Nebula Sync loads
   the staged URL on its next Compose update. Check external clients separately.
6. Set `KUMA_ACTIVE=dedicated`, run **verify** and **backup**, then observe
   a full weekly cycle. **retire** records acceptance and allows bulk rebuilds.
   It ends quick rollback. The old container remains stopped.

Before retirement, **rollback** with `KUMA_ACTIVE=handoff` stops the target
and resumes the preserved source and original routing. Set `KUMA_ACTIVE=services`
afterward. Both VMs must be reachable. New history is not merged back.
If staging data remains after a failed attempt, inspect it before retrying.
Migration refuses to overwrite an existing guest database.
