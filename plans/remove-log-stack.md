# Retire centralized logging

Removing the deployment roles leaves existing installations running. On hosts that are staying in place, stop and disable alloy.service before retiring Loki. Remove the Alloy package and retire its Grafana repository if nothing else uses it.

On the services VM, apply the updated Docker auto-update configuration so it cannot restart Loki. Run `docker compose down` in the Loki Compose directory under the deployment user's home. Remove the dedicated TCP 3100 and 9096 firewall allowances after checking for other consumers.

If the earlier Grafana retirement is still pending, stop its Compose project in the same way and review TCP 3000, monitors and credentials. Keep historical data and backups until no longer needed.

Check local logs with `journalctl` and `docker compose logs`. Verify services with `ansible-playbook playbooks/local/verify_services.yml`.
