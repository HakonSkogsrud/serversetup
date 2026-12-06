# Retire the Grafana dashboard

The repository no longer deploys or backs up Grafana. Alloy continues to forward logs to Loki.

Normal playbooks leave the existing Grafana container in place. To retire it on the services VM, stop the Grafana Compose project from `/home/<template.user>/grafana` and apply the updated Docker auto-update configuration. A VM rebuild is unnecessary.

After checking for other consumers, remove the dedicated TCP 3000 firewall allowance and retire any Grafana-only monitor or credentials. Retain the Grafana data and backups until they are no longer needed. Loki's ports, storage, and backups still serve the logging pipeline.

No live cleanup has been performed.
