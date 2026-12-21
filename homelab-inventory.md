# Homelab process and role inventory

Static review of the repository at `f347ff6`. This covers 12 Ansible playbooks, 36 roles and two deployment workflows. Schedules are the checked-in settings, subject to host overrides and local time. Live timers, route approvals, node identities, backup freshness and recovery have not been verified. Plans and diagnostic artifacts are supporting material and do not establish deployment state.

## Deployment entry points

Both manually dispatched workflows in [.github/workflows](.github/workflows) set up the self-hosted runner, install Ansible dependencies and collections, load SSH credentials, run the same ten playbooks in the order shown below, and report success or failure through Pushover. The recreate workflow sets `force_recreate=true` for Samba, Services, Immich and secondary Pi-hole. The GitHub runner and Fedora playbooks are separate entry points.

| Playbook under [playbooks](playbooks) | Process |
| --- | --- |
| `proxmox_primary/proxmox.yml` | Prepare primary hypervisor template automation, Sanoid snapshots, Syncoid replication, package updates, ZFS key loading, LAN-to-tailnet routing and disk health. |
| `proxmox_primary/samba.yml` | Create or reconcile the Samba guest, bootstrap AlmaLinux, attach VirtioFS storage, configure file sharing, updates and reboot. |
| `proxmox_primary/subnet_router.yml` | Provision the primary router, bootstrap the guest, configure forwarding, routing identity, firewall and Tailscale Serve, then install maintenance timers. |
| `proxmox_primary/services.yml` | Run pre-change backups for Syncthing, Uptime Kuma, CouchDB, Vaultwarden and Pi-hole where applicable. Provision the guest, set up routes and VirtioFS, then deploy the shared application stack, proxy and health checks. |
| `proxmox_primary/nextcloud.yml` | Gate replacement on backup, prepare ZFS and Proxmox directory mapping and snapshot, reconcile the guest, restore or validate its Tailscale identity, configure Serve, deploy Nextcloud and reconcile Caddy on Services. |
| `proxmox_primary/immich.yml` | Run pre-change backup logic on the existing guest, reconcile VM/storage, bootstrap the guest, deploy Immich and configure container and OS maintenance. |
| `proxmox_secondary/proxmox2.yml` | Prepare the secondary hypervisor and its AlmaLinux v2 template, schedule update/reboot and disk checks, and restore the MacBook CPU governor after deployment. |
| `proxmox_secondary/pihole_secondary.yml` | Switch the secondary host governor for deployment, provision the guest, bootstrap, configure Podman-based Pi-hole and internet checks, then restore host powersave. |
| `proxmox_secondary/subnet_router_secondary.yml` | Provision the peer router with the secondary host/template and the same router and Serve roles; wrap deployment in governor changes. |
| `backupserver/backupserver.yml` | Configure the backup target's maintenance, disk checks and Tailscale node with route acceptance. Syncoid runs on the primary hypervisor. |
| `proxmox_primary/github_runner.yml` | Provision and bootstrap the dedicated runner VM, then configure runner registration/service, firewall, updates/reboots and static routing. |
| `local/fedora.yml` | Configure updates for the local Fedora host. |

## Role inventory

Names map directly to directories under [roles](roles). Core dependencies come from role metadata and playbook calls.

| Role | Responsibility and dependencies |
| --- | --- |
| `almalinux_vm_bootstrap` | First-boot full package update, complete kernel modules, reboot and kernel verification. Saves a completion marker. |
| `create_template_vm` | Install the Proxmox cloud-image/template generation script and timer. Uses host-specific AlmaLinux image architecture. |
| `create_vm` | Prepare Proxmox API dependencies, clone or explicitly replace a VM, reconcile resources, disk and VirtioFS mappings, then start and wait for SSH. |
| `proxmox_config` | Enable ZFS key loading through systemd at boot. |
| `macbook_pro_cpu_governor` | Set deployment performance mode and schedule a powersave fallback. Explicit restore tasks return the host to powersave. |
| `mount_virtiofs` | Create guest mountpoint and persist VirtioFS in fstab. Shared by Samba, Immich, Nextcloud, Syncthing and Services. |
| `mount_probe` | Run periodic mount responsiveness checks on Services and retain diagnostic state/dumps. |
| `samba` | Install and configure Samba accounts and shares over VirtioFS, apply SELinux booleans, and manage firewall/services. |
| `docker` | Add Docker CE repo, load Red Hat networking modules, install and enable Docker and grant user access. Depends on firewall. |
| `podman` | Install EPEL metadata, Podman and Compose provider and verify the runtime. Used by secondary Pi-hole. |
| `docker_auto_update` | Run a periodic Docker refresh script on Docker hosts where assigned, including Services and Immich. Depends on Docker. |
| `firewall` | Establish firewalld and its Python integration. Consumers own their application rules. |
| `github_runner` | Install runner tooling, obtain registration token, handle version changes and registration, configure SELinux and run as a systemd service. |
| `sanoid` | Configure local ZFS snapshot and retention policy plus a post-snapshot Uptime Kuma heartbeat. |
| `syncoid` | Replicate ZFS datasets from primary Proxmox to eligible backup pools, with a lock and monitoring heartbeat. |
| `disk_health` | Install disk monitoring prerequisites and deploy periodic health checks. |
| `scheduled_update` | Apply host package updates through a daily systemd timer with apt/dnf branches. |
| `scheduled_reboot` | Schedule host reboot and log successful boot through a separate notification service. |
| `internet_monitor` | Run connectivity probes on the secondary DNS guest. |
| `caddy` | Render and deploy the shared reverse proxy and manage firewall access. Imports CouchDB and Vaultwarden defaults to derive ports. |
| `couchdb` | Deploy Compose/config and firewall rules. Back up live data to SMB and conditionally restore missing/empty data from local or SMB archives. |
| `echovault` | Deploy the Compose app using persistent SMB-backed data. No dedicated app backup task. |
| `immich` | Deploy Compose and media storage, schedule backups, restore backup files when PostgreSQL data is absent. Depends on Docker, firewall and VirtioFS. |
| `nextcloud` | Deploy and configure Compose, app integrations and mounted persistent storage. Validate dumps/config, restore database/config/data, and handle replacement identity separately. Depends on Docker, firewall and VirtioFS. |
| `pihole_docker` | Deploy primary DNS with Docker Compose and firewall rules. Provide explicit backup and restore tasks using shared SMB storage and a Pi-hole configuration sentinel. |
| `pihole_podman` | Deploy secondary DNS with Podman Compose, retire legacy Docker processes where present, restore Pi-hole configuration when missing, enable restart handling and verify DNS. |
| `pihole_health` | Periodically check both Pi-hole instances and report health to monitoring. |
| `nebula_sync` | Deploy Docker Compose sync from primary Pi-hole to secondary Pi-hole and report to Kuma. |
| `syncthing` | Migrate legacy native service and SMB paths to container and mounted storage. Back up and restore `config.xml`; data has a separate storage lifecycle. |
| `uptimekuma` | Deploy the monitoring server, back up its data, validate backup with an isolated container and restore when data is missing. |
| `vaultwarden` | Deploy the password-vault server and container storage, create scheduled SQLite backups, and restore from the newest suitable backup directory when needed. |
| `tailscale_installation` | Install and enable tailscaled using distro-specific tasks. |
| `tailscale_node` | Enroll the backupserver, set hostname and accept routes when requested. Depends on installation. |
| `tailscale_subnet_router` | Manage both routers' forwarding, firewalld policy, enrollment, route advertising and controller-side identity files. Depends on installation and firewall. |
| `tailscale_static_route` | Persist and apply a LAN route toward a subnet router on hosts that need tailnet reachability. |
| `tailscale_serve` | Configure an HTTPS reverse proxy on an enrolled node, with backend and path set by caller/defaults. |

## Recurring and recovery processes

| Process | Checked-in schedule or trigger |
| --- | --- |
| Cloud image refresh | Both Proxmox hosts check upstream checksum Sunday 03:00; template regeneration follows a change. |
| Host patching and reboot | Package updates daily. Default reboot Thursday 00:00 where the reboot role is assigned. First-boot AlmaLinux updates are separate. |
| Container refresh | Docker auto-update Wednesday 03:00. Secondary Pi-hole uses Podman restart handling for boot. |
| ZFS | Sanoid local snapshot policy on primary. Syncoid sends datasets to the backupserver Monday 03:00. |
| Application backups | Immich and Kuma 01:00, CouchDB 02:00, Vaultwarden 02:15, Nextcloud default 02:30. Pi-hole and Syncthing explicit backup tasks are invoked from Services pre-change orchestration. |
| Health checks | Pi-hole after 5 min then every 30 min. Internet and mount probes default to 1 min. Disk checks default to 5 min after boot then every 6 h. |
| Recovery | VM replacement, persistent storage reattachment, application restore and Tailscale identity are separate steps. Verify recoverability at each layer and test on a safe target before combining them. |

## AlmaLinux and secondary hardware

| Why it exists | Repository impact |
| --- | --- |
| AlmaLinux cloud image choice | `create_template_vm` on each Proxmox host, the image defaults and per-host overrides, `create_vm` template selection, and first-boot `almalinux_vm_bootstrap` on guests. Nextcloud also uses the bootstrap marker in its identity restore flow. |
| Old secondary MacBook CPU with AlmaLinux 10 | [host_vars/proxmox2.yml](host_vars/proxmox2.yml) selects the `x86_64_v2` image and secondary-only template. [README.md](README.md) records that EL10 Docker packages cannot run on that CPU, so secondary Pi-hole uses Podman Compose inside the guest. Keep the runtime and template exceptions when sharing Pi-hole logic. |
| MacBook power management | Governor performance mode, fallback and explicit powersave restoration are host hardware policy. They are independent of the guest distribution. |
| Enforcing SELinux | Samba enables share-related booleans. GitHub runner installs SELinux bindings, sets persistent file context and applies it with the system interpreter. Kuma's isolated backup-validation container uses a private `:Z` relabel for scratch data. Audit permissions, SELinux labels and VirtioFS behavior together before changing storage paths. |
| RHEL-family packaging and networking | Docker CE repo and package setup, firewalld and bindings, Podman's EPEL/Compose setup, Tailscale's Alma install and netfilter module setup, and DNF updates. Firewall policy, container runtime and maintenance remain architectural responsibilities across OSes. |
| AlmaLinux network persistence | AlmaLinux 10+ uses a NetworkManager dispatcher for the Tailscale static route. Older RHEL uses network scripts. Proxmox uses its Debian if-up hook. Check supported hosts before retiring a branch. |
| Independent infrastructure | Proxmox, VirtioFS, ZFS snapshots and replication, GitHub orchestration and application-level recovery remain even if the VM distribution changes. |

## Tailscale call graph and simplification

| Host or entry point | Current configuration |
| --- | --- |
| Primary and secondary router guests | Their playbooks call `tailscale_subnet_router` (which brings installation and firewall), followed by `tailscale_serve`. Serve defaults to HTTPS 443 at the root path and forwards to Caddy on Services. Routing and the HTTP proxy are separate capabilities. |
| Backupserver | Calls `tailscale_node` (which brings installation). Its playbook sets its hostname and asks it to accept routes. |
| Nextcloud | Uses dedicated identity restoration on a replacement guest, invokes `tailscale_installation` within its identity flow, checks daemon state, and configures Serve at HTTPS 443 on `/` toward `http://127.0.0.1:18080`. It also reruns Caddy on Services to reconcile shared proxy configuration. |
| Primary Proxmox, Services, runner | Call `tailscale_static_route`. This is a route through a LAN gateway to reach tailnet traffic. It does not enroll the hosts through that role. |

1. **Installation.** Debian-family tasks configure an APT repository and start tailscaled. Red Hat-family tasks probe for the package, run the upstream installer with retry when absent, enable the daemon and persist and load netfilter modules. The split is distro-specific. Separate its package/service responsibilities from enrollment.
2. **Ordinary node enrollment.** `tailscale_node` invokes `tailscale up --reset` with auth key and hostname on each run and marks it changed. [The existing refactor plan](plans/refactor-tailscale-node-safe-updates.md) describes a status-driven split: log in when unenrolled, use `tailscale set` for normal preference updates, and make disruptive reset explicit. Start here because routine runs on the backupserver can affect the path used to administer it.
3. **Router identity.** The role polls status for Running or NeedsLogin. It stops tailscaled only on the unenrolled path and can restore the node's machine ID and daemon state from per-host files on the Ansible controller. It fetches missing identity files on later steps and leaves existing files in place. The repository tracks four files under the router role’s files directory. Verify their provenance, protection and freshness, and verify that each controller can recover the intended identity.
4. **Router networking.** The router role sets kernel forwarding, configures LAN SSH and direct Tailscale UDP access, and manages firewalld zones, interface binding, masquerade and trust rules. New enrollment sets hostname, advertised routes and SNAT. An already-running router with a local state file can have routes updated via `tailscale set`. Primary and secondary router roles are shared already. Preserve both instances, their identities, and independent access during changes.
5. **Router convergence.** The enrollment gate uses controller file existence as well as live status. A present but unusable state file can block fresh enrollment, and a running node without a local state file skips route reconciliation on that pass. Separate the decision to restore identity from the decision to reconcile live preferences. Compare normalized CIDR sets instead of substring matching, report actual changes, and fail clearly if identity recovery is required. Verify advertised and approved routes separately in the live environment.
6. **Serve.** The role imports Caddy defaults, then applies `tailscale serve --bg` and always marks the task changed. Make backend URL and path explicit at router and Nextcloud call sites, compare current Serve configuration before applying, and retain each caller's intended endpoint. Check which services are proxied through Caddy and which are served directly before removing proxy configuration.
7. **Static routing.** Debian persists the route with an if-up hook, older RHEL with a route file, and AlmaLinux 10+ with a NetworkManager dispatcher. Red Hat also attempts immediate application. Verify the next hop and post-reboot behavior from primary Proxmox, Services and runner. Investigate replacing a static route only after confirming how that host reaches the tailnet and what happens on router failover.
8. **Replacement and verification.** Compare Nextcloud and router identity handling for a shared low-level status check or restore primitive. Keep per-service recovery policy and identity separate. Verify healthy reruns, new enrollment, stale or missing recovery files, route drift, reboot persistence, proxy targets and one-router-at-a-time failover before consolidating the router playbooks.

## Simplification shortlist

| Priority | Pattern and evidence | Smallest useful change |
| --- | --- | --- |
| 1 | The two GitHub workflow files repeat setup, ordered playbook calls and Pushover notifications. | Share orchestration or use a single explicit mode with an allowlist for forced recreation. Keep the replacement gate visible. |
| 2 | Tailscale backupserver resets and router preference updates are implemented separately with different triggers. | Establish status-driven enrollment first, then converge routine preferences and Serve using live checks. |
| 3 | Script, service, timer, daemon reload and enable/start recur in the backup, monitoring and maintenance roles. | Share unit deployment only after comparing restart-on-change, persistent timers and privilege requirements. Keep commands, timers and recovery policy configurable. |
| 4 | The two subnet-router playbooks share VM creation, bootstrap, routing, proxy and maintenance phases. | Share guest orchestration, keep host/template inputs and secondary governor hooks explicit. |
| 5 | Pi-hole roles share image/configuration, directories, SMB backup and restore conventions; Podman adds legacy Docker retirement, restart service and DNS validation. | Pull out common inputs and recovery tasks where archive and ownership contracts match. Keep Docker and Podman deployment paths and both DNS instances. |
| 6 | Several roles depend on firewalld, Docker and VirtioFS through role metadata, while playbooks also invoke some of them explicitly. | Trace dependency order and parameters before removing explicit calls. Verify storage is mounted before restore and startup. |
| 7 | Backup roles share orchestration but protect different data. CouchDB uses live data archives, Vaultwarden SQLite, Kuma validated archives, Syncthing configuration only, Nextcloud has DB/config/data, Immich has app and database needs. | Share destination, logging or unit setup only where semantics match. Check full recovery coverage and freshness before deleting layers. |
| 8 | Sanoid, Syncoid and application health scripts each implement monitoring callbacks. | Consider sharing the notification behavior while retaining distinct probes and snapshot versus off-host replication signals. |

Use the inventory as a baseline for a short live reconciliation pass. The highest-value evidence is active systemd units, backup age and tested restores, effective Tailscale routes and Serve targets, and the secondary CPU/runtime constraints.

## Detailed review of create_vm

[create_vm](roles/create_vm) is called by eight guest playbooks. The playbooks choose the hypervisor and pass VM inputs, then configure the guest in a subsequent play. The role currently performs hypervisor Python setup, optional destruction, clone and first-boot networking, hardware reconciliation, start, and an SSH banner probe. Its handler separately reboots and repeats the probe. The useful foundations are the shared role, explicit VMIDs, per-host template choice and network configuration before first start.

### Failure modes and better boundaries

| Priority | What the role does today | Recommended change |
| --- | --- | --- |
| Critical | `force_recreate` stops and purges the existing VMID before the role verifies the replacement template, storage, mapping or network. A rerun after a partial or successful replacement can destroy the newly created guest too. Backup and snapshot handling differ by caller. | Make replacement a separate, per-VM operation. Validate the exact source and target, and require application-specific recovery evidence before mutation. Use the existing [safe replacement plan](plans/safe-vm-replacement.md) for staged validation and rollback. Keep the old guest recoverable and isolate the candidate so it cannot reuse the production IP, mounted writable state or Tailscale identity before cutover. Establish which copy owns writes after cutover. |
| High | Both presence probes suppress every `qm status` failure. The clone and network update share one shell task, so the second command can run after a failed clone and determine the shell's return status. If clone succeeds and the network update fails, a retry skips the entire task because the VM exists. | Classify absence explicitly and surface unexpected failures. Split clone and configuration into separate `command` tasks with `argv`. Validate ownership before mutating an existing VMID, then reconcile intended preboot cloud-init settings on retries. Treat network changes on an established guest as a separate operation with access verification. [Ansible command module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html) |
| High | CPU, memory, disk and VirtioFS changes all notify a reboot. The role starts a stopped guest and checks its banner before the handler runs, so a new or previously stopped guest can receive an extra reboot. A later task failure can also leave an already-written config pending. | Apply configuration before first start. For running VMs, inspect active and pending config, distinguish changes that require downtime, and make any permitted power transition explicit before handing off to the guest play. Verify applied settings after restart and consider stop/start if the particular device change requires it. [Proxmox qm reference](https://pve.proxmox.com/pve-docs/qm.1.html) |
| High | Disk resize runs for any different recognized G/M string, including a smaller requested size. Missing disks and unrecognized sizes silently skip. VirtioFS checks tag substrings, so it can miss wrong options or similar tags. `onboot=1` is written only when another resource changes. | Validate disk presence, compare normalized sizes, only grow, and fail clearly if an incompatible size is requested. Compare parsed VirtioFS mapping and `expose-xattr` exactly. Define the behavior of an omitted mapping separately from explicit removal. Compare `onboot` independently. [Proxmox qm reference](https://pve.proxmox.com/pve-docs/qm.1.html) |
| High | A listening OpenSSH endpoint can be the wrong guest or be unable to authenticate. It does not establish that the guest booted a new kernel or completed cloud-init. | Keep the banner probe for early diagnostics if useful. In each guest play, before facts or provisioning, validate Ansible transport, confirm expected guest identity, then wait for initial cloud-init when appropriate. If reboot matters, compare boot IDs before and after. Preserve the AlmaLinux bootstrap kernel check and Nextcloud identity sequencing. [Ansible wait_for_connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html) |
| Medium | The CLI operates on the Ansible target while the JSON config read addresses `create_vm_target_node`. Some callers pass literal VMIDs, others read shared inventory. The role hardcodes /24, and most of its defaults are under high-precedence role vars. | Use one inventory-backed guest definition for node, VMID, template, IP/prefix/gateway and resources. Validate the local hypervisor identity against the queried node. Move tunable defaults into role defaults and assert required identifiers and mappings before mutating. Preserve the secondary AlmaLinux v2 template selection. |
| Medium | The role installs Python, venv, proxmoxer and requests on the hypervisor and changes the interpreter fact, but its Proxmox operations use `qm` and `pvesh`. | Verify subsequent tasks have no dependency on the interpreter override before removing these tasks. Keep native CLI where it is already appropriate, particularly for explicit device management. An API-module migration should solve a specific problem. `community.proxmox.proxmox_kvm` itself lacks check and diff support and restricts some updates. [Ansible Proxmox KVM module](https://docs.ansible.com/projects/ansible/latest/collections/community/proxmox/proxmox_kvm_module.html) |
| Medium | `--check` can skip command-based status tasks while the config read explicitly runs, leading to missing results or a query for a VM that was never cloned. Both workflows lack a shared concurrency group. | Provide a read-only discovery and plan path that reports changes, destructive intent and downtime for existing and absent guests. Serialize both workflows without canceling an active deploy, and account separately for local runs and template refresh when they can touch the same resources. [Ansible check mode](https://docs.ansible.com/projects/ansible/latest/playbooks_checkmode.html), [GitHub Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) |

### Refactor order

1. Add preflight and explicit discovery, split clone from network reconciliation, and make failure diagnostics identify the node, VMID and phase. Keep the current CLI and caller interface for this increment.
2. Make repeated reconciliation converge without extra starts or reboots. Validate disk, cloud-init and VirtioFS state before boot. Move authenticated readiness into guest plays.
3. Move destructive replacement to a separately reviewed cutover path per workload. Establish isolated validation, backup/restore evidence, rollback and serialization before retiring the current flag.
4. Consolidate inventory inputs and remove unused hypervisor Python setup after checking downstream dependencies.

Use a disposable guest to verify fresh clone, a second run with zero VM mutations, interruption immediately after clone, an unexpected status error, an occupied VMID, smaller requested disk size, pending hardware changes, failed SSH authentication, and overlapping requests. Exercise secondary template selection and a VirtioFS guest before rolling out broadly. No live VM behavior was tested in this review.

## Code-level fixup review

The follow-up used three parallel static reviews and a local shell simulation. The priorities below distinguish changes that can ship independently from changes that need a workload migration.

### 1. Make VM provisioning safe to retry

[Discovery and clone](roles/create_vm/tasks/create_vm.yml#L64), [resource reconciliation](roles/create_vm/tasks/create_vm.yml#L86), [power handlers](roles/create_vm/handlers/main.yml#L2)

- **Confirmed shell failure masking.** A local stub made clone return 42 and set return 0. With the role's sequential shell structure, set still executed and the combined exit status was 0. If discovery misclassifies an occupied VMID as absent, a failed clone can therefore be followed by an attempted configuration change on that ID. Split the commands and validate that the discovered VM belongs to this guest before writing.
- **Retry after partial success.** If clone succeeds and cloud-init network configuration fails, a retry skips both because the destination exists. Discover once against the intended node, distinguish missing from an operational error, then reconcile network separately. If a partially configured clone is stopped, repair its preboot settings and reread them before first start. For existing running guests, report IP drift separately and require an explicit network change path.
- **State and ownership.** The read-only config query targets the node in role variables, while qm commands run on the SSH target. Assert alignment before clone or destroy. VMID alone is insufficient ownership evidence. Compare expected identity against existing metadata, and fail with specific diagnostics when it conflicts. Check for foreign-node ownership where relevant.
- **Second increment.** Compare normalized disk sizes and disallow shrinking, match complete VirtioFS slot values including xattr exposure, reconcile onboot independently, and distinguish desired, pending and active config. Boot stopped guests once. Make a power transition for a running guest explicit. Add a separate guest-side authenticated readiness check.
- **Verification.** Use a stub command harness to assert no set after failed clone, no mutation after ambiguous discovery, and no clone on recovery of a known partial VM. On a disposable VM, test interruption immediately after clone, a clean rerun, a wrong node or occupied VMID, and first boot with both VirtioFS slots. Keep destructive cutover out of this fixup. The pre-destruction probe already runs for force mode even when the VM is absent; its nonzero result is the ambiguity to solve.

### 2. Separate subnet-router recovery from normal route reconciliation

[Identity and startup](roles/tailscale_subnet_router/tasks/tailscale_subnet_router.yml#L3), [firewall](roles/tailscale_subnet_router/tasks/tailscale_subnet_router.yml#L89), [route and backup conditions](roles/tailscale_subnet_router/tasks/tailscale_subnet_router.yml#L177)

| Live state and controller evidence | Current result | Proposed result |
| --- | --- | --- |
| Running, backup present | Route update depends on substring check and reports unchanged even when applying changes. | Compare canonical CIDR sets, set only on drift, report changed and reread preferences. |
| Running, backup absent | Route update skips, then missing recovery files can be fetched. | Reconcile preferences from the live node independently. Capture verified identity separately. |
| NeedsLogin, valid state available | Restore files and restart. Subsequent status controls the route path. | Validate the recovery artifact as a unit, restore only to the intended guest, and verify expected enrolled identity before changing preferences. |
| NeedsLogin, stale or rejected state available | Presence suppresses enrollment even if restored state is unusable. | Fail with an actionable recovery error. Fresh enrollment changes identity and should be a separate explicit decision. |
| NeedsLogin, no state available | Stop/start occurs on the identity path even if there is no state to copy. Enrollment follows if the second probe does not show Running. | Skip file-restore service interruption when there is nothing to restore. Enroll only after a positive NeedsLogin classification. |
| Status fails or is unexpected | Initial probe retries. Later failures can collapse into the NeedsLogin default, depending on backup presence. | Report the status error and preserve existing identity. Do not use a generic command failure as evidence that login is required. |

The safest first change is route-only reconciliation for Running nodes, with no identity changes. Validate the input and JSON shape before comparing, including empty routes, duplicates, order differences, partial matches and absent Self data. Treat the approved routes in the control plane as a separate verification. The firewalld ACCEPT target is reapplied only when the zone is created, so investigate drift on an existing zone separately. Check forwarding after the sysctl handler applies and test both router instances one at a time. Keep the stored machine ID and daemon state private and document who owns their refresh and recovery.

### 3. Remove routine resets from the backupserver node role

[Node task](roles/tailscale_node/tasks/tailscale_node.yml#L2), [backupserver caller](playbooks/backupserver/backupserver.yml#L8), [existing plan](plans/refactor-tailscale-node-safe-updates.md)

- This is a single direct playbook caller. It opts into accepted routes and sets a hostname. Preserve those values and verify the backupserver remains reachable through the same route before and after the change.
- For Running, compare supported preferences and apply changes through set only when necessary, including an explicit false value when the caller intends to stop accepting routes. Use authenticated up only after confirming NeedsLogin. Separate failed, stopped or unrecognized status from NeedsLogin. Reserve reset for an explicit recovery operation.
- Keep auth-bearing enrollment tasks out of Ansible output. Avoid printing sensitive state when collecting probe fixtures. Treat output masking and process-argument visibility as separate considerations.
- Test Running with matching and differing preferences, NeedsLogin, daemon unavailable, and explicit recovery. Verify that routine runs neither require the enrollment key nor reset unrelated preferences. Roll out this small change separately from router state handling.

### 4. Consolidate deployment workflows while preserving the force matrix

[Update workflow](.github/workflows/update-homelab.yml#L1), [recreate workflow](.github/workflows/recreate-selected-homelab-vms.yml#L1)

**Correction to the original inventory.** The recreate workflow forces **four** VMs. Secondary Pi-hole is included alongside Samba, Services and Immich. It still runs all ten playbooks in order. A direct diff shows a different display name and exactly four playbook command changes. Setup and success/failure notifications are duplicated.

| Position | Playbook | Force in recreate mode |
| --- | --- | --- |
| 1 | Primary Proxmox | No |
| 2 | Samba | Yes |
| 3 | Primary subnet router | No |
| 4 | Services | Yes |
| 5 | Nextcloud | No |
| 6 | Immich | Yes |
| 7 | Secondary Proxmox | No |
| 8 | Secondary Pi-hole | Yes |
| 9 | Secondary subnet router | No |
| 10 | Backupserver | No |

- Keep the two dispatch entry points if preserving today's operator workflow matters. Put the shared serial job in one reusable workflow with a typed mode input and explicitly passed secrets. Apply the force argument only to the four fixed entries. A single dispatch workflow with a typed selector is also viable if changing the UI is acceptable.
- Preserve fail-fast order and per-playbook visibility. Avoid a parallel matrix because later guest or backup plays can depend on earlier infrastructure, and parallelism makes interruption harder to reason about. Keep explicit failure reporting and distinguish notification errors from deployment errors.
- Share one concurrency group across both dispatch paths and keep in-progress cancellation disabled for live deployments. The current cleanup deletes shared runner-side collection and temp paths. Prefer job-scoped scratch and dependency locations if runner jobs can overlap. GitHub serialization does not cover local runs or hypervisor-side template timers.
- Verify using a stub ansible-playbook that records invocations without credentials. Compare both modes against the matrix above, inject an early playbook failure, assert later steps skip and failure notification is selected, and lint the refactor. Review each destructive caller's recovery separately. Samba and secondary Pi-hole have no explicit pre-replacement backup play, whereas Services and Immich have pre-change backup logic with different coverage. Preserve the secondary Podman and old-CPU path.

Suggested change order is the VM retry fix, the backupserver node role, router route-only convergence, and workflow consolidation. Identity recovery and destructive replacement can then be reviewed with workload-specific recovery evidence.

## Replacing AlmaLinux with Fedora CoreOS or another guest OS

Replacing AlmaLinux across the guest fleet is in scope. Compare candidates against the actual simplification goal: one predictable provisioning path, fewer distro-specific roles, fewer maintenance mechanisms and tested recovery. The Proxmox hosts, Fedora workstation and existing backupserver are separate decisions. Do not infer guest CPU compatibility from the hypervisor's ability to boot.

| Architecture | What it simplifies here | What it costs here |
| --- | --- | --- |
| Fedora CoreOS for container guests | Replaces guest package-upgrade and scheduled-reboot roles with an image-based OS lifecycle. A standard container service model can replace some bespoke runtime setup. | Requires an Ignition provisioning path and a plan for host tooling, storage, routing and ongoing application deployment. Introducing it alongside AlmaLinux initially adds a second path. |
| Debian stable cloud images across guests | Retains cloud-init and package-based Ansible. A single guest distro could avoid the AlmaLinux first-boot and EL10 Docker exceptions if the chosen images and packages run on both hypervisors. | Still needs a patch/reboot policy and distro-specific porting for packages, firewall, networking and security policy. CPU compatibility and runtime choice still require validation. |
| AlmaLinux with a common container runtime and cleaner provisioning | Keeps the verified AlmaLinux v2 template path and isolates whether Podman standardization alone removes enough duplication. | Keeps AlmaLinux bootstrap and conventional OS updates. Preserves distro-specific host policy. |

### Fedora CoreOS impact on existing code

| Current area | Replacement or remaining work |
| --- | --- |
| `create_template_vm` and `create_vm` | Use the stable-stream QEMU artifact and per-VM Butane source compiled to Ignition. Keep VM identity, disks, mappings and safe lifecycle logic in Proxmox automation. Replace the cloud-init network/key stage with Ignition and early network configuration. Upstream publishes a QEMU/libvirt flow using fw_cfg. Validate how the actual Proxmox versions, permissions and storage will deliver Ignition, and whether the chosen mechanism survives backup/restore and placement changes. Validate per-VM inputs before first start. [Fedora CoreOS FAQ](https://github.com/coreos/fedora-coreos-docs/blob/main/modules/ROOT/pages/faq.adoc), [Fedora CoreOS libvirt guide](https://github.com/coreos/fedora-coreos-docs/blob/main/modules/ROOT/pages/getting-started-libvirt.adoc) |
| `almalinux_vm_bootstrap`, `scheduled_update`, `scheduled_reboot` | Remove these on migrated guests once the chosen image boots with required modules and Zincati owns OS updates. Use maintenance windows or coordinated reboot policy where peers provide the same service. Verify boot, rollback and service recovery after an actual update. [Zincati](https://github.com/coreos/zincati) |
| `docker`, `podman`, `docker_auto_update` | Fedora CoreOS ships Docker and Podman. Verify the exact image and any Compose tooling needed. Retain Compose for the first OS comparison if practical, then test Podman Quadlet on a small service as a separate consolidation experiment. Decide independently how app images are promoted and rolled back. [Fedora CoreOS FAQ](https://github.com/coreos/fedora-coreos-docs/blob/main/modules/ROOT/pages/faq.adoc), [Podman auto-update documentation](https://docs.podman.io/en/latest/markdown/podman-auto-update.1.html) |
| Ansible guest roles | Keep Ansible for Proxmox and ongoing reconciliation where useful. Ignition applies first-boot config, so decide who owns subsequent systemd and app changes. Test SSH, interpreter availability, package-dependent modules and existing /usr-local script paths. Use layering or a derived image only for necessary host packages, and count their maintenance cost. [Ignition](https://github.com/coreos/ignition), [rpm-ostree layering](https://coreos.github.io/rpm-ostree/layering/) |
| Security, storage and recovery | Keep SELinux requirements, required labels, ownership, firewall and mount ordering explicit. Validate VirtioFS xattrs, container bind mounts and failure when storage is absent. OS rollback leaves /var state in place and cannot roll back an app database migration. Continue app-level restore tests and ZFS replication. [Fedora CoreOS FAQ](https://github.com/coreos/fedora-coreos-docs/blob/main/modules/ROOT/pages/faq.adoc) |

### Workload order

1. **Disposable primary-side VM with a small HTTP container** is the first comparison. Model the EchoVault or Caddy container shape with dummy state, an independent IP and an isolated endpoint. Test provisioning, updates, authenticated readiness and restoration. Avoid using the real proxy, DNS or runner as the first test.
2. **Secondary Pi-hole** is a good runtime comparison because it already uses Podman. First boot the exact candidate image using the secondary VM CPU model and start the exact Pi-hole image. Fedora CoreOS could eliminate the EL10 Docker package constraint if both image and runtime are compatible, but that remains unverified. Keep the working secondary DNS while testing port 53, preserved configuration, Nebula Sync, health reporting and staggered reboots.
3. **Services, Immich and Nextcloud** test real persistence, VirtioFS, database migration, app backups and identity recovery. Move one app or a copy of one stack first. For Nextcloud, preserve its dedicated Tailscale identity and Serve flow, and use an isolated candidate with copied data until cutover.
4. **Samba, routers and GitHub runner** are the hardest tests for a full AlmaLinux replacement. Samba depends on host packages, SELinux policy and VirtioFS. Routers depend on daemon state, kernel forwarding, firewall zones and predictable reboot behavior. The runner depends on host tooling, SELinux execution policy and availability during deployment. If these workloads need multiple custom CoreOS images or extensive layering, a uniform conventional distro may simplify the full fleet more.

### Decision test

Run a CoreOS pilot and a conventional cloud-init pilot against the same requirements. Count which roles, templates and timers disappear, which new configuration and build steps are introduced, and how often each would need attention. Require reproducible first boot on primary, a compatibility boot on secondary, a repeatable application update, an OS update and rollback, recovery of application state and a demonstrated cutover without duplicated production identity. Make the fixup to create_vm discovery and retry behavior independently because it benefits either route. CPU compatibility, real Proxmox Ignition delivery and workload recovery were not tested in this review.

## Deep dive on Fedora CoreOS, Debian 13 and AlmaLinux 10

**Working recommendation.** Treat Debian 13 as the leading full-fleet replacement candidate, Fedora CoreOS as the leading image-based container guest candidate, and AlmaLinux 10 as the baseline to beat. Test Debian on both hypervisors first because it can reuse the cloud-init path and exercise the old CPU question quickly. Try CoreOS on the primary next to measure the cost of a second provisioning model. Keep runtime choice constant while comparing the operating systems whenever possible.

### Platform tradeoffs

| Decision | Fedora CoreOS stable stream | Debian 13 stable | AlmaLinux 10 |
| --- | --- | --- | --- |
| Provisioning on Proxmox | Butane compiles to Ignition for first boot. Prove delivery and regeneration per VM before adopting. Upstream has tracked native Proxmox integration separately from its QEMU/libvirt path. | Generic amd64 cloud image and cloud-init keep existing IP, SSH and hostname inputs conceptually intact. Verify the image variant, default user, network renderer and disk growth. | Current official cloud-image flow is already exercised. Separate standard and v2 image selections reflect secondary host constraints. |
| Host OS lifecycle | Stable is a continually promoted stream. Zincati applies OS updates and coordinates reboot timing. Test rollback, maintenance windows and monitoring. | Conventional APT, a fixed stable series and a future major-version migration. Debian lists full support until August 2028 and LTS through June 2030. Verify coverage for packages that matter. | Conventional DNF within a long-lived enterprise major release. AlmaLinux lists active support through May 2030 and security support through May 2035, with current minor releases superseding older ones. |
| Host packages and policies | Best fit for a small, predictable host footprint. Keep necessary host packages explicit and count layers or derived images as ongoing maintenance. Retain and test SELinux. | Install server tools through APT. Map SELinux-specific behavior to effective confinement and filesystem permissions on the chosen image. Check loaded AppArmor profiles and enforce compensating policy where needed. | Existing DNF and SELinux code remains useful. Improve its structure by separating reusable policy from distro package and label operations. |
| Container stack | Docker and Podman available in the base. Validate Compose delivery or evaluate Quadlet separately. | Official Debian Podman package includes Quadlet. Docker publishes a Debian 13 repository with Compose plugin. Both are viable hypotheses for an old-CPU boot and application test. | Keep current Docker on primary and Podman on secondary, or test Podman on primary to remove the runtime split. Third-party EL10 packages can still require a newer CPU than the v2 OS image. |
| Recovery and state | Previous OS deployments can be rolled back. Persistent application state still needs its own backups and schema-compatible restore plan. | Use a known image and reproducible configuration to rebuild. Use workload-specific restore and optional Proxmox rollback with explicit state ownership. | Current backup and recovery practices carry over. Same-VMID destruction before validating a replacement remains a risk. |

Sources for the table are [Fedora CoreOS releases](https://github.com/coreos/fedora-coreos-tracker/blob/main/RELEASES.md), [Fedora CoreOS Proxmox integration tracker](https://github.com/coreos/fedora-coreos-tracker/issues/1652), [Debian 13 release information](https://www.debian.org/releases/trixie/), [Debian cloud image announcement](https://www.debian.org/News/2025/20250809), [Debian AppArmor guidance](https://wiki.debian.org/AppArmor/HowToUse), [Debian Podman file list](https://packages.debian.org/trixie/amd64/podman/filelist), [Docker on Debian](https://docs.docker.com/engine/install/debian/), [AlmaLinux lifecycle](https://wiki.almalinux.org/release-notes/) and [AlmaLinux 10 architecture notes](https://wiki.almalinux.org/release-notes/10.0.html).

### What the migration would change in this repository

- **Template and VM creation.** Keep one hypervisor lifecycle interface and explicit per-image first-boot input. Debian requires a new image definition and provisioning validation while retaining the current cloud-init design. CoreOS needs an Ignition delivery adapter, validation before boot, per-guest payload ownership and an explicit method to regenerate payloads during restore or host movement. Avoid cloning an already-initialized guest as a universal CoreOS template. AlmaLinux needs the smallest change here. All three benefit from fixing ownership checks, network retries, disk size comparison, VirtioFS reconciliation and replacement preflight.
- **OS package and update roles.** Factor package selection out of shared app roles. For Debian adapt `docker`, `podman`, `firewall` and any direct package calls, verify existing APT update handling, and decide if security patching and reboot policy should be owned by the existing timers or a distro-standard process. For CoreOS retire DNF/apt and unconditional weekly reboot tasks on migrated guests after proving the OS update cycle. Preserve the hypervisor maintenance and template processes separately. Retaining AlmaLinux still permits simplification of first-boot preparation and timer deployment.
- **Tailscale and firewall.** Debian could reuse the existing Debian-family Tailscale install branch after checking its repository selection. Proxmox's if-up hook does not prove that it is right for the chosen Debian guest renderer. On CoreOS, test the host daemon installation strategy and required modules, persistence and firewall management. For each candidate preserve router forwarding, firewall behavior, machine identity and separate redundancy. Apply the same status-driven node and router fixes regardless of distribution.
- **Storage and state.** Proxmox VirtioFS, ZFS and off-host replication stay in scope under all three. Verify actual guest mount availability, the installed kernel, xattrs, numeric ownership, mount failure behavior, and services starting only after required storage is present. Compare backup output and a restore on the target OS. Treat Nextcloud database/app versions and identity separately from OS bootability.
- **Container deployment.** Start with existing Compose definitions and current image versions where the candidate supports them. A second experiment may replace Compose with Quadlet, but record how multi-container dependencies, health checks, networking, restart order, secrets and backup/restore tooling translate. Inspect code using Docker-specific commands, including auto-update, Kuma's isolated backup validation and service backup scripts. Avoid interpreting runtime consolidation as an OS-specific benefit.
- **Security and operator access.** Establish the post-migration SSH user and interpreter, firewall defaults, daemon and share permissions, container confinement and backup access. Port the Samba booleans and runner file contexts as requirements expressed in terms of what each workload may access. A distribution change alone provides no evidence that the new policy is equivalent.

### Conditions by workload

| Workload | Main acceptance criterion | Candidate implication |
| --- | --- | --- |
| Services | Start dependencies after storage is mounted, route Caddy correctly, verify DNS and health callbacks, restore app data and verify labels and ownership. | Debian can preserve the overall Compose model. CoreOS becomes attractive when host customization stays small. |
| Secondary Pi-hole | Boot the exact image and CPU model, start the exact container, serve TCP/UDP 53, sync configuration, reboot and retain state. | This is the eligibility gate for a uniform fleet. Check each OS image, runtime package and application image independently. AlmaLinux v2 plus Podman is the existing baseline. |
| Immich and Nextcloud | Restore against a compatible database/app version, prove VirtioFS and preserve private endpoint identity where required. | None of the candidates removes this work. Keep recovery independent of OS rollback. |
| Samba | Verify share auth, resulting permissions and confinement under real client operations. | Debian and AlmaLinux fit a native service. CoreOS needs an explicit choice about host packages or containerized Samba and its storage semantics. |
| Tailscale routers | Verify forwarding, route approvals, identity retention and one-router-at-a-time failover. | Debian and AlmaLinux have native install paths already represented in the repo. CoreOS must demonstrate a maintainable equivalent and coordinated reboots. |
| GitHub runner | Provision and register cleanly, build and deploy with pinned tooling, and remain independent of the rollout it drives. | A conventional guest is the lower-change fit. If containerizing the runner, validate SSH agent, dependencies, permissions and persistence as their own migration. |

### Pilot sequence and decision gates

1. **Record the AlmaLinux baseline.** Count OS-specific inputs, package setup, templates, maintenance timers and runtime differences. Capture hypervisor versions, guest CPU models and current disk/network conventions. Choose a disposable workload with persistent test data and a restore check.
2. **Boot Debian on primary and secondary.** Use the same cloud-init contract and test a representative Compose stack plus the exact secondary Pi-hole runtime and image. Test a second provision, OS patch and reboot, authenticated readiness, mount-dependency failure and restore.
3. **Boot Fedora CoreOS on primary.** Use a separate VM definition and verify the Ignition path from a fresh disk. Test update and reboot timing, OS rollback and independent app data recovery. Repeat installation from repository inputs only. Test the exact build on secondary before proposing it fleet-wide.
4. **Compare operational burden.** Count provisioning mechanisms, OS-specific branches, package layers, runtime variants, timers, and recovery modes. If Debian clears the CPU and native-service gates with one cloud-init path, favor it for a broader migration. If CoreOS removes more maintenance than it adds and no native-role sprawl appears, consider it for the container guests. If neither reduces that burden enough, keep AlmaLinux and take the provisioning and runtime fixups independently.

This is a source-based comparison. No image boot, Proxmox delivery path, CPU instruction baseline for the selected artifacts, performance measurement or recovery exercise was verified live.

## Deep dive on backup, restore and VirtioFS

**The design is sound in layers.** Application backups make guest replacement possible, host ZFS snapshots provide local history, and Syncoid copies that history to another machine. The highest-priority defect is that the current Syncoid script can send a success heartbeat after skipping every destination. The biggest unknown is whether a usable copy can be recovered on a clean hypervisor without the original VM, controller or mounted shares.

### Storage and recovery map

| Host data or guest state | Access path and consumers | Recovery path |
| --- | --- | --- |
| `storage/smb` | Primary Proxmox directory mapping `smb` → VirtioFS → `/mnt/storage/smb` on Services, Samba and Immich. Includes shared files, EchoVault data, many app backup artifacts and some Immich media. | Recover the dataset and expected properties from local snapshot or backupserver; recreate the directory mapping before attaching guests. Samba re-exports the live data to SMB clients. |
| `storage/syncthing` | Services has a second VirtioFS device for the `syncthing` tag, mounted at `/mnt/storage/syncthing`. | Recover file data from dataset history and recover the app configuration from its separate backup. Confirm identity and folder configuration before reconnecting peers. |
| `storage/nextcloud` | Dedicated primary dataset and directory mapping, mounted at `/mnt/storage/nextcloud` on the Nextcloud guest. Persistent Nextcloud files and DB dumps depend on this path. | Recover a consistent dump/config/files set, then restore the DB and verify application state. Restore the guest's Tailscale identity separately if reusing its endpoint. |
| VM root disks and guest-local state | Created by `create_vm`; several Compose project directories and databases live on guest-local storage. | Rebuild from Ansible and import app-level backup artifacts. Verify whether VM-level backups also exist in Proxmox/PBS. The checked-in Syncoid script enumerates the three shared datasets above, so it does not establish VM disk coverage. |
| Secondary DNS guest | Podman-based secondary Pi-hole checks `/mnt/storage/smb/pihole_docker` for restore archives. Its playbook gives the guest no VirtioFS device and has no explicit mount or artifact transfer for that path. | Verify how a fresh secondary receives an archive, especially when the primary is down. Configuration sync is useful for operational redundancy and has a separate failure mode from retaining versioned recovery data. |
| Infrastructure and recovery material | Proxmox mappings, datasets and encryption keys, credentials, VM declaration, runtime versions, and Tailscale node state are all needed in some recoveries. | Inventory which items are reproducible from Git, which are in the vault/controller, and which need independent protected copies. Prove pool unlock and recovery with the primary offline. |

The mapping tag is a Proxmox resource identifier, the guest mount source, and part of each application's storage contract. [create_vm](roles/create_vm/tasks/create_vm.yml#L123) configures the slot and xattrs. [mount_virtiofs](roles/mount_virtiofs/tasks/mount_virtiofs.yml) creates the guest directory and uses state mounted with default options. Only Nextcloud's playbook explicitly creates its directory mapping. Verify where the SMB and Syncthing mappings are provisioned and record exact host paths, mountpoints, owners, ACLs and labels for recovery. Proxmox directory mappings point to host directories. Treat the files exposed through them as a separately protected dataset even if VM backups exist. [Proxmox VE administration guide](https://pve.proxmox.com/pve-docs/pve-admin-guide.pdf)

### Application recovery contracts

| Workload | What the repo captures | Main restore risk and improvement |
| --- | --- | --- |
| Nextcloud | Locked backup, VirtioFS check, maintenance mode and paused cron, PostgreSQL custom dump written to temp and checked with pg_restore, version metadata, persistent config/files, plus a pre-recreate dataset snapshot. The restore uses an in-progress marker and existing config credentials. | Pair dump, config and files with the same recovery point. A scheduled dump and a later snapshot can contain files from different points in time. Archive/list checks do not prove recovery. Test a real import and confirm maintenance mode, permissions, sample downloads and background jobs after restore. |
| Immich | PostgreSQL dump written atomically after gzip validation. Then Compose stops for an rsync mirror of project data. Thumbnails and encoded videos are intentionally stored separately on the shared dataset. | Dump and file mirror are published in separate steps, so a failed rsync can leave a mixed generation. The DB-directory existence check can also suppress a retry after a partial import. Stage a generation with a completion marker, use PostgreSQL error-stop and readiness checks, and verify media references and version compatibility. |
| Uptime Kuma | Online backup with a lock, isolated validation container, archive checks and staged publication. Manual pre-replacement backup runs without the scheduled heartbeat. | Strongest existing validation pattern. Test restore of a known monitor and history in an isolated instance, with outbound checks disabled. Keep a recovery signal independent of Kuma itself so loss of the monitor cannot hide loss of backups. |
| Vaultwarden | SQLite online backup plus RSA key, config and attachments where present. Keeps 30 named directories. Restore selects a recent directory and fixes ownership. | The directory becomes visible before all files are copied. A failed run can leave the newest candidate incomplete. Use staging and atomic publication, record required and optional files, validate SQLite integrity and test unlocking and retrieving attachments using a disposable test vault. |
| CouchDB | Scheduled archive reads the live data tree and writes to a fixed archive name. Pre-change tasks also fetch a controller copy. Restore can pick controller or persistent storage. | The write can replace the previous archive before success. The code establishes no application-consistency check for live archiving. Validate recovery with active writes or use an explicit supported database backup or quiesce method. Stage the archive, retain versions and select the newest verified copy across locations. |
| Syncthing | Explicit pre-change copy of config.xml to the shared backup area. File data is on the separate Syncthing dataset. | Verify whether node identity files and intentionally required state are covered elsewhere. A config-only restore does not establish that peers accept the rebuilt node or that an old tree cannot propagate unwanted changes. Start disconnected and confirm shares and identity first. |
| Pi-hole | Primary archives configuration/data in an explicit pre-change task and stops its container when Compose exists. Both Docker and Podman restore from the archive convention. | Arrange a restart attempt even when archive creation fails, and stage before deleting or replacing live data. Verify pre-replacement backup policy for secondary and how it can obtain a known-good archive without relying on primary DNS. |
| Samba and EchoVault | Underlying shared data is in ZFS replication scope. Samba configuration is reconstructed from its role; EchoVault has no separate app backup task. | Test SMB access and owner/ACL semantics from a client. Determine whether EchoVault needs app-specific quiescing or an export for a consistent restore. |

Evidence is in the backup and restore tasks and scripts in [Nextcloud](roles/nextcloud), [Immich](roles/immich), [Uptime Kuma](roles/uptimekuma), [Vaultwarden](roles/vaultwarden), [CouchDB](roles/couchdb), [Syncthing](roles/syncthing) and [Pi-hole](roles/pihole_docker). Use Kuma's staged validation and Nextcloud's restore marker as starting points for shared behavior. Keep the database-specific method separate.

### Off-host replication and recovery point

[Sanoid](roles/sanoid/tasks/sanoid.yml#L25) takes recursive snapshots for the three datasets with retention of two daily, three weekly, two monthly and one yearly snapshot, and no hourly tier. [Syncoid](roles/syncoid/templates/syncoid.sh.j2) runs Monday at 03:00, enumerates wdred and sgblack, attempts to import each pool, unlocks it, replicates the existing snapshots with `--no-sync-snap` and exports the pool after completion. ZFS snapshots capture filesystem state at a point in time. Application quiescing or a recoverable DB backup determines whether that state is usable for an application restore. [OpenZFS snapshots](https://openzfs.github.io/openzfs-docs/Basic%20Concepts/Datasets/Snapshots%20and%20Clones.html), [OpenZFS send and receive](https://openzfs.github.io/openzfs-docs/Basic%20Concepts/Operations/Send%20and%20Receive.html)

1. **Require evidence before sending a healthy heartbeat.** If both pools are unavailable or skipped, the loop still reaches the unconditional success log and push. Define whether both pools are required or they intentionally rotate. Enforce the planned destination policy, track all expected dataset outcomes per pool, and alert on zero complete copies and overdue expected rotations. Use destination snapshot age to measure freshness. A success HTTP transport status is separate from an accepted HTTP response.
2. **Fix lock ownership and cleanup.** The check/write PID file is non-atomic. The EXIT trap is installed before the lock is acquired, so a rejected second run can remove the first run's lock. Use an fd-backed flock. Track which pools the job imported and export those on all exit paths where appropriate. Avoid exporting a preexisting pool a human or restore job owns. Verify unlock behavior when a key is already loaded.
3. **Measure useful recovery age.** Seven days is the replication interval, not a guaranteed recovery point. The newest remote dataset snapshot can predate the most recent successful run, and the latest app artifact can be older again. A failed weekly run increases that gap. Measure age per dataset and per usable application artifact. Decide separate targets for password vault, cloud files, family media and reconstructible services.
4. **Prove independence.** A copy on another machine protects against loss of the primary host. A pool export alone does not prove offline or off-site protection. Verify actual physical disconnect, rotation, access controls and ability to unlock the copy after losing the primary and runner. Treat backupserver management and credentials as part of the recovery drill.

### VirtioFS reliability and design options

- **Fail closed on the right filesystem.** An empty guest mount directory can exist even if the shared mount is absent. Require the exact expected VFS type, tag and mountpoint before creating app dirs, restoring, starting containers or pruning backups. Put the dependency in systemd as well as Ansible so reboot and unattended start behave consistently. Nextcloud is the closest reference. Kuma and Immich currently check that the SMB path is a mountpoint. That is weaker than verifying its identity.
- **Separate missing from hung.** The existing [mount probe](roles/mount_probe/templates/mount_probe.sh.j2) performs a bounded stat and collects diagnostics. It defaults to the SMB mount, so give Syncthing and Nextcloud equivalent checks where useful. A stat can pass while an application-specific read/write fails. Use isolated canary I/O, correlate guest blocked tasks with virtiofsd/QEMU and host ZFS health, and keep diagnostic output off the affected share. The [May incident artifacts](artifacts/virtiofs-failure) document symptoms and virtiofsd processes but do not establish the cause. Exercise recovery in a disposable guest before automating restarts, unmounts or VM resets.
- **Keep VirtioFS where host-owned shared data helps.** It lets several guests access the same host-backed tree and keeps ZFS snapshot management on the host. Reduce blast radius with per-workload mappings where sharing is unnecessary. Record UID/GID, xattr and ACL expectations and test them after restore. Exact mapping and xattr reconciliation also belongs in the create_vm fixup.
- **Consider a VM-managed virtual disk for exclusive application data.** This removes the shared-directory dependency from that workload and gives it a VM-owned storage contract. It changes where you snapshot, replicate and restore. For genuinely shared, multi-client storage, evaluate network filesystems only if portability or migration matters more than the extra network dependency. Do not move live databases between storage types without workload-specific validation.

### First fixups and recovery drills

| Order | Fixup or drill | Evidence of completion |
| --- | --- | --- |
| 1 | Make Syncoid fail clearly when no intended pool receives all expected datasets; fix locking and cleanup. | Mock zero pools, one unavailable pool, failed dataset, unlock already done, overlapping runs and failed export. Confirm service/monitor results in each case. |
| 2 | Add reusable, exact mount identity checks to backup jobs and startup dependencies. | On disposable guests test missing mount, wrong mount, hung probe and reboot. No live app data or archives are written under an unmounted path. |
| 3 | Restore Vaultwarden or Kuma from a **backupserver** snapshot into isolated storage. | Verify identity/DB/attachments or monitors, measure copy age and restore time, and avoid production ports and notifications. This exercises off-host data and app restore together. |
| 4 | Restore Syncthing files plus config and Nextcloud DB/config/files from deliberate checkpoints. | Prove primary-host loss recovery, document required mappings and keys and verify the application against the same data generation. |
| 5 | Review where VirtioFS adds value after the drill. | Decide per workload between shared mount and VM-owned disk using observed recovery time, operational complexity and failure isolation. |

This review is static. It establishes the intended paths and concrete code behavior. It does not establish the live mappings, destination snapshot age, pool rotation, availability of VM-level backups, cause of the prior VirtioFS incident or successful recovery.
