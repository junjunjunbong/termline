# Post-hoc comparison using archived answers

## Test 1. Translation rename recall

| Method | Micro | File macro | Files |
|---|---:|---:|---:|
| termline | 69/202 (34.2%) | 47.3% | 67 |
| find-and-replace | 170/202 (84.2%) | 80.1% | 67 |
| skip URLs and code | 170/202 (84.2%) | 80.1% | 67 |
| model alone | 170/202 (84.2%) | 80.1% | 67 |
| model edits guarded by termline | 169/202 (83.7%) | 80.0% | 67 |
| termline with model answers on review cards | 167/202 (82.7%) | 77.0% | 67 |

| Language | Method | Hits / rows | Recall |
|---|---|---:|---:|
| de | termline | 4/15 | 26.7% |
| es | termline | 0/4 | 0.0% |
| fr | termline | 1/27 | 3.7% |
| id | termline | 4/13 | 30.8% |
| it | termline | 1/6 | 16.7% |
| ja | termline | 0/22 | 0.0% |
| ko | termline | 39/76 | 51.3% |
| pl | termline | 13/15 | 86.7% |
| pt-br | termline | 0/10 | 0.0% |
| ru | termline | 0/2 | 0.0% |
| zh-cn | termline | 7/12 | 58.3% |
| de | find-and-replace | 15/15 | 100.0% |
| es | find-and-replace | 0/4 | 0.0% |
| fr | find-and-replace | 27/27 | 100.0% |
| id | find-and-replace | 13/13 | 100.0% |
| it | find-and-replace | 6/6 | 100.0% |
| ja | find-and-replace | 0/22 | 0.0% |
| ko | find-and-replace | 76/76 | 100.0% |
| pl | find-and-replace | 14/15 | 93.3% |
| pt-br | find-and-replace | 9/10 | 90.0% |
| ru | find-and-replace | 0/2 | 0.0% |
| zh-cn | find-and-replace | 10/12 | 83.3% |
| de | skip URLs and code | 15/15 | 100.0% |
| es | skip URLs and code | 0/4 | 0.0% |
| fr | skip URLs and code | 27/27 | 100.0% |
| id | skip URLs and code | 13/13 | 100.0% |
| it | skip URLs and code | 6/6 | 100.0% |
| ja | skip URLs and code | 0/22 | 0.0% |
| ko | skip URLs and code | 76/76 | 100.0% |
| pl | skip URLs and code | 14/15 | 93.3% |
| pt-br | skip URLs and code | 9/10 | 90.0% |
| ru | skip URLs and code | 0/2 | 0.0% |
| zh-cn | skip URLs and code | 10/12 | 83.3% |
| de | model alone | 15/15 | 100.0% |
| es | model alone | 0/4 | 0.0% |
| fr | model alone | 27/27 | 100.0% |
| id | model alone | 13/13 | 100.0% |
| it | model alone | 6/6 | 100.0% |
| ja | model alone | 0/22 | 0.0% |
| ko | model alone | 76/76 | 100.0% |
| pl | model alone | 14/15 | 93.3% |
| pt-br | model alone | 9/10 | 90.0% |
| ru | model alone | 0/2 | 0.0% |
| zh-cn | model alone | 10/12 | 83.3% |
| de | model edits guarded by termline | 14/15 | 93.3% |
| es | model edits guarded by termline | 0/4 | 0.0% |
| fr | model edits guarded by termline | 27/27 | 100.0% |
| id | model edits guarded by termline | 13/13 | 100.0% |
| it | model edits guarded by termline | 6/6 | 100.0% |
| ja | model edits guarded by termline | 0/22 | 0.0% |
| ko | model edits guarded by termline | 76/76 | 100.0% |
| pl | model edits guarded by termline | 14/15 | 93.3% |
| pt-br | model edits guarded by termline | 9/10 | 90.0% |
| ru | model edits guarded by termline | 0/2 | 0.0% |
| zh-cn | model edits guarded by termline | 10/12 | 83.3% |
| de | termline with model answers on review cards | 14/15 | 93.3% |
| es | termline with model answers on review cards | 0/4 | 0.0% |
| fr | termline with model answers on review cards | 27/27 | 100.0% |
| id | termline with model answers on review cards | 13/13 | 100.0% |
| it | termline with model answers on review cards | 6/6 | 100.0% |
| ja | termline with model answers on review cards | 0/22 | 0.0% |
| ko | termline with model answers on review cards | 76/76 | 100.0% |
| pl | termline with model answers on review cards | 14/15 | 93.3% |
| pt-br | termline with model answers on review cards | 9/10 | 90.0% |
| ru | termline with model answers on review cards | 0/2 | 0.0% |
| zh-cn | termline with model answers on review cards | 8/12 | 66.7% |

The run reports 9 Korean whitelist rows as not attempted.
The input page was absent for 3 candidate rows, including 0 attempted rows.

## Test 2. English contributor edits

| Method | Rename recall | Rename file macro | Keep accuracy | Keep file macro | Damage | Review | No mention | Spelling preserved after apply |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| termline | 32/110 (29.1%) | 35.9% | 49/58 (84.5%) | 89.9% | 0 | 2 | 7 | 58/58 (100.0%) |
| find-and-replace | 110/110 (100.0%) | 100.0% | 0/58 (0.0%) | 0.0% | 51 | 0 | 7 | 7/58 (12.1%) |
| skip URLs and code | 110/110 (100.0%) | 100.0% | 41/58 (70.7%) | 59.0% | 10 | 0 | 7 | 48/58 (82.8%) |
| model alone | 110/110 (100.0%) | 100.0% | 46/58 (79.3%) | 87.7% | 4 | 1 | 7 | 54/58 (93.1%) |
| model edits guarded by termline | 110/110 (100.0%) | 100.0% | 49/58 (84.5%) | 89.9% | 2 | 0 | 7 | 56/58 (96.6%) |
| termline with model answers on review cards | 110/110 (100.0%) | 100.0% | 49/58 (84.5%) | 89.9% | 2 | 0 | 7 | 56/58 (96.6%) |

## Review counts

| Method | Translated rows | English rename rows | English retained positions |
|---|---:|---:|---:|
| termline | 98 | 78 | 2 |
| find-and-replace | 0 | 0 | 0 |
| skip URLs and code | 0 | 0 | 0 |
| model alone | 0 | 0 | 1 |
| model edits guarded by termline | 0 | 0 | 0 |
| termline with model answers on review cards | 0 | 0 | 0 |

A rename takes precedence when a scored line has both a rename and a review.

## Model answers

Model: gpt-6.2-sol with xhigh reasoning.
Documents: 106.
Failed answers: 0.
Rewritten lines with no registered old term: 47.
Documents without token usage: 0.
Monetary cost: Per-run charge unavailable. Codex CLI on a flat-rate ChatGPT subscription; no per-call charge. Token counts are in each call record.

- Cache write input tokens: 0
- Cached input tokens: 583296
- Input tokens: 1897371
- Output tokens: 47151
- Reasoning output tokens: 23605
- Check CLI activity for content/es/docs/concepts/architecture/master-node-communication.md at 002aeb0809448c014a5f73e9085129cba1f87554: error
- Check CLI activity for content/ko/docs/concepts/services-networking/service.md at 00e20afc8a63be5485e9cd49738f8649bac0d25f: error
- Check CLI activity for content/en/docs/setup/best-practices/cluster-large.md at 0703805305dd1c348641fa6eaa43295f4e73e2e0: error
- Check CLI activity for content/id/docs/reference/glossary/kube-apiserver.md at 075d40d7fd52a8187161758120aa3b32ccaed437: error
- Check CLI activity for content/ko/docs/tutorials/kubernetes-basics/create-cluster/cluster-intro.html at 0a6e7bf8f4edc7b796644e06bff902a103ecf75d: error
- Check CLI activity for content/ko/docs/tutorials/kubernetes-basics/deploy-app/deploy-intro.html at 0a6e7bf8f4edc7b796644e06bff902a103ecf75d: error
- Check CLI activity for content/id/docs/reference/glossary/kube-controller-manager.md at 0afe61c0da859c8ea1c105bed91889a48d3d14c1: error
- Check CLI activity for content/id/docs/reference/glossary/kube-scheduler.md at 0afe61c0da859c8ea1c105bed91889a48d3d14c1: error
- Check CLI activity for content/ko/docs/tasks/administer-cluster/highly-available-master.md at 0b3ee6bbd500214f8e2491e700848bd3d6052610: error
- Check CLI activity for content/ko/docs/concepts/architecture/nodes.md at 0e19aed5dc0c8088809343e62d572494505916d4: error
- Check CLI activity for content/ko/docs/concepts/workloads/pods/pod-lifecycle.md at 0e54ed2d3742c1ad2147a216efcf2bea7748de9f: error
- Check CLI activity for content/de/docs/concepts/architecture/master-node-communication.md at 164f8485c70be51ec76e05860545ae828b57bb96: error
- Check CLI activity for content/en/docs/reference/setup-tools/kubeadm/implementation-details.md at 16e460faa1863ac108af219e9efcf37d66c4d622: error
- Check CLI activity for content/pl/docs/reference/glossary/kube-apiserver.md at 17e45d842c402c73950355db30a4450c7a0fea15: error
- Check CLI activity for content/fr/docs/concepts/overview/components.md at 1a4b3988ae6eede0507ebe83851a80cc785e0c77: error
- Check CLI activity for content/en/docs/concepts/architecture/nodes.md at 1b1917c16c13d6c5d786b69bd52f93c98b31bed8: error
- Check CLI activity for content/zh-cn/docs/tutorials/kubernetes-basics/create-cluster/cluster-intro.html at 1c1e5f21e45343e10c133220174ce8fa638ea2c9: error
- Check CLI activity for content/ko/docs/setup/production-environment/windows/user-guide-windows-containers.md at 1cd35c2a42e9d65007e344d278b2f1c66101fa2d: error
- Check CLI activity for content/ja/docs/concepts/architecture/nodes.md at 1ea8a1701c396913d9d644f3d0046678bea3e8ba: error
- Check CLI activity for content/en/docs/concepts/storage/volumes.md at 1f433637fed8101b436e121868c8c087346b4721: error
- Check CLI activity for content/ko/docs/reference/glossary/cluster.md at 207c65404292e913f3146b01a2f139e57f468977: error
- Check CLI activity for content/ko/docs/reference/glossary/kube-controller-manager.md at 207c65404292e913f3146b01a2f139e57f468977: error
- Check CLI activity for content/ko/docs/reference/glossary/kube-scheduler.md at 207c65404292e913f3146b01a2f139e57f468977: error
- Check CLI activity for content/pt-br/docs/concepts/architecture/master-node-communication.md at 2318028ec43fae92e28901a81dcb01a46c43903c: error
- Check CLI activity for content/fr/docs/concepts/architecture/master-node-communication.md at 2bdd12a88eca9f35d7e2aea3c8c4e20bdb48b17f: error
- Check CLI activity for content/fr/docs/concepts/architecture/nodes.md at 2bdd12a88eca9f35d7e2aea3c8c4e20bdb48b17f: error
- Check CLI activity for content/ja/docs/concepts/workloads/pods/pod-lifecycle.md at 306d3f0ca221c934074a85befb1251a7a153081c: error
- Check CLI activity for content/ko/docs/concepts/storage/volumes.md at 32cf18ecd20444a14d6595c5a28eda78927995f6: error
- Check CLI activity for content/en/docs/tasks/debug-application-cluster/monitor-node-health.md at 34e8b55fafba2c1b6e012a06e391574e50036ee7: error
- Check CLI activity for content/zh-cn/docs/concepts/cluster-administration/_index.md at 381209aed8f27d2e2cbd830bf97c933041f02dfe: error
- Check CLI activity for content/en/docs/concepts/architecture/control-plane-node-communication.md at 3c3b91d34840802897147895b8427124139068bb: error
- Check CLI activity for content/ko/docs/concepts/cluster-administration/_index.md at 46f365220982582e9bf753e1ddf4cdab90099813: error
- Check CLI activity for content/pt-br/docs/tutorials/kubernetes-basics/deploy-app/deploy-intro.html at 52ac6f811ce710105c5eb621ada65a951ba33035: error
- Check CLI activity for content/en/docs/concepts/cluster-administration/_index.md at 549c08c428cbe4f6f2b7f258f5d2191df3776ab3: error
- Check CLI activity for content/en/docs/reference/command-line-tools-reference/kubelet-tls-bootstrapping.md at 55a6fd25392838caded57e447bbb4dff8f9650f5: error
- Check CLI activity for content/en/docs/concepts/architecture/control-plane-node-communication.md at 5750f0682205f6f58a2b2ffa093e4ed9a226d5a9: error
- Check CLI activity for content/zh-cn/docs/tutorials/kubernetes-basics/deploy-app/deploy-intro.html at 594aa2157efeb01150b19b574e6a028dc6d1968f: error
- Check CLI activity for content/en/docs/setup/best-practices/node-conformance.md at 59ee6ed38d074e7ea5426858357fe8047fe6c9a7: error
- Check CLI activity for content/en/docs/tasks/administer-cluster/highly-available-control-plane.md at 5d4f35d5ebff2cbcf0194119f640059cd3c2f08f: error
- Check CLI activity for content/ru/docs/tutorials/kubernetes-basics/explore/explore-intro.html at 5d5ba138a0d704bca977ac8350d0418b281a6fe7: error
- Check CLI activity for content/en/docs/reference/setup-tools/kubeadm/implementation-details.md at 64ebeb3645a876b62ef845901789cf01e50c393a: error
- Check CLI activity for content/ko/docs/concepts/architecture/nodes.md at 68ab7c8aeb9532d111154cfd612f66ac862f6915: error
- Check CLI activity for content/ko/examples/controllers/daemonset.yaml at 68ab7c8aeb9532d111154cfd612f66ac862f6915: error
- Check CLI activity for content/ko/examples/controllers/fluentd-daemonset-update.yaml at 68ab7c8aeb9532d111154cfd612f66ac862f6915: error
- Check CLI activity for content/ko/examples/controllers/fluentd-daemonset.yaml at 68ab7c8aeb9532d111154cfd612f66ac862f6915: error
- Check CLI activity for content/ko/docs/concepts/architecture/nodes.md at 6b3329701cb2914e37606b4353e522cc7913ed52: error
- Check CLI activity for content/ja/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm.md at 6b4712e47d81a53caddf8428c9e0c781f0fc0e02: error
- Check CLI activity for content/en/docs/tasks/administer-cluster/encrypt-data.md at 6b6c7a2df8d68b2744ee16ff2d32fca2f2fc9a2d: error
- Check CLI activity for content/id/docs/concepts/architecture/master-node-communication.md at 6ecca925b879776792142c796822194ede3722e2: error
- Check CLI activity for content/zh-cn/docs/tasks/administer-cluster/encrypt-data.md at 7059282cdb91f7438f0db8c195c3aa8e109e89a4: error
- Check CLI activity for content/ko/docs/tutorials/services/source-ip.md at 7094fbb5ab3558dd73d117edbf586db17eac4155: error
- Check CLI activity for content/ja/docs/setup/best-practices/node-conformance.md at 71af97ed70ba90cc71f05e26597cac836f5de1d6: error
- Check CLI activity for content/pl/docs/concepts/overview/components.md at 735259f7326e30191cf5826efafe2473b07b771c: error
- Check CLI activity for content/pl/docs/reference/glossary/cluster.md at 735259f7326e30191cf5826efafe2473b07b771c: error
- Check CLI activity for content/pl/docs/reference/glossary/kube-controller-manager.md at 735259f7326e30191cf5826efafe2473b07b771c: error
- Check CLI activity for content/pl/docs/reference/glossary/kube-scheduler.md at 735259f7326e30191cf5826efafe2473b07b771c: error
- Check CLI activity for content/ja/docs/concepts/overview/components.md at 7874c4d53653acbfe8e39d03bea71ebee29d5a23: error
- Check CLI activity for content/ko/docs/setup/best-practices/cluster-large.md at 7ad462732815aa318c954f9993d1686d69524ac9: error
- Check CLI activity for content/ko/docs/setup/best-practices/node-conformance.md at 7ad462732815aa318c954f9993d1686d69524ac9: error
- Check CLI activity for content/zh-cn/docs/reference/glossary/kube-controller-manager.md at 8359e556a8aa799648c605fc18a83afb2c74cfe6: error
- Check CLI activity for content/en/docs/tutorials/kubernetes-basics/create-cluster/cluster-intro.html at 843be43d2ade63c148be4f8a3053e90c64807347: error
- Check CLI activity for content/zh-cn/docs/tutorials/kubernetes-basics/explore/explore-intro.html at 8ab89bff256d26fbd3029dbb44f94a753df6812c: error
- Check CLI activity for content/en/docs/concepts/overview/components.md at 8f8bb5c2bfad2d1c973792b98f5d5d466aabe5a0: error
- Check CLI activity for content/en/docs/reference/glossary/cluster.md at 8f8bb5c2bfad2d1c973792b98f5d5d466aabe5a0: error
- Check CLI activity for content/en/docs/reference/glossary/kube-controller-manager.md at 8f8bb5c2bfad2d1c973792b98f5d5d466aabe5a0: error
- Check CLI activity for content/en/docs/reference/glossary/kube-scheduler.md at 8f8bb5c2bfad2d1c973792b98f5d5d466aabe5a0: error
- Check CLI activity for content/ko/docs/tasks/administer-cluster/highly-available-control-plane.md at 98cdc3685f379a019839a5e4ee00d4b262340791: error
- Check CLI activity for content/en/docs/tasks/administer-cluster/highly-available-master.md at 9f8abfadd0c458d5df3cec55a15c104924f97df5: error
- Check CLI activity for content/en/docs/setup/production-environment/tools/kubeadm/troubleshooting-kubeadm.md at a4a78f435cf1f2011e4dd018cf6442acdbcab7cf: error
- Check CLI activity for content/en/docs/concepts/architecture/nodes.md at a54e81ece4548689b88b955c240aa5e1a9534b38: error
- Check CLI activity for content/en/docs/tutorials/services/source-ip.md at a869f00509cea5e00ccbd3b770f47e060c4d1cd4: error
- Check CLI activity for content/en/docs/concepts/architecture/nodes.md at ad4505dade01dcf2438656ce35436135954a5034: error
- Check CLI activity for content/en/examples/admin/cloud/ccm-example.yaml at aef172862ab54c33e57d6aaefb8ffbd147f9dde7: error
- Check CLI activity for content/en/examples/controllers/daemonset.yaml at aef172862ab54c33e57d6aaefb8ffbd147f9dde7: error
- Check CLI activity for content/en/examples/controllers/fluentd-daemonset-update.yaml at aef172862ab54c33e57d6aaefb8ffbd147f9dde7: error
- Check CLI activity for content/en/examples/controllers/fluentd-daemonset.yaml at aef172862ab54c33e57d6aaefb8ffbd147f9dde7: error
- Check CLI activity for content/ko/docs/tasks/tools/install-kubectl-linux.md at b181193907a2d463429dab9d6105a9156b7ce74e: error
- Check CLI activity for content/ko/docs/tasks/tools/install-kubectl-macos.md at b181193907a2d463429dab9d6105a9156b7ce74e: error
- Check CLI activity for content/ko/docs/tasks/tools/install-kubectl-windows.md at b181193907a2d463429dab9d6105a9156b7ce74e: error
- Check CLI activity for content/ko/docs/concepts/architecture/control-plane-node-communication.md at b86347d72a084d990d0bc1be1ef89dc443f3d12b: error
- Check CLI activity for content/en/docs/tasks/tools/install-kubectl-linux.md at b890226ee2895422702e3d31164220f146da3573: error
- Check CLI activity for content/en/docs/tasks/tools/install-kubectl-macos.md at b890226ee2895422702e3d31164220f146da3573: error
- Check CLI activity for content/en/docs/tasks/tools/install-kubectl-windows.md at b890226ee2895422702e3d31164220f146da3573: error
- Check CLI activity for content/en/docs/tasks/administer-cluster/kms-provider.md at bcc5507d797a55ea26d765c23c724add00d3b4c2: error
- Check CLI activity for content/fr/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm.md at c2e1e7b9176ad1435800f28827f5f90d89577fda: error
- Check CLI activity for content/ko/docs/concepts/overview/components.md at c8ce9801a599f59f238d000d0d5193e825d182b6: error
- Check CLI activity for content/ja/docs/concepts/architecture/master-node-communication.md at c9c77d2bc52cdae63198ca3fe777e88f4069b8e3: error
- Check CLI activity for content/de/docs/reference/glossary/kube-apiserver.md at cb27724d3e9176f3fa0680a566159f0e4ff18d01: error
- Check CLI activity for content/de/docs/reference/glossary/kube-controller-manager.md at cb27724d3e9176f3fa0680a566159f0e4ff18d01: error
- Check CLI activity for content/de/docs/reference/glossary/kube-scheduler.md at cb27724d3e9176f3fa0680a566159f0e4ff18d01: error
- Check CLI activity for content/ja/docs/reference/glossary/kube-apiserver.md at cb2b9f34f1d1718bcbb1d93740185919c4fb4812: error
- Check CLI activity for content/ja/docs/reference/glossary/kube-controller-manager.md at cb2b9f34f1d1718bcbb1d93740185919c4fb4812: error
- Check CLI activity for content/ja/docs/reference/glossary/kube-scheduler.md at cb2b9f34f1d1718bcbb1d93740185919c4fb4812: error
- Check CLI activity for content/ko/docs/concepts/security/overview.md at ccc0444c4d7452e145c4336d021fec2067d95aeb: error
- Check CLI activity for content/it/docs/concepts/architecture/master-node-communication.md at cd93cad54fca2f2ba6f752516c3ee9e8e2137c9f: error
- Check CLI activity for content/en/docs/concepts/security/overview.md at d4f302e848df5e6cfc8790e7a798ed42175a18b7: error
- Check CLI activity for content/en/docs/setup/production-environment/tools/kubeadm/high-availability.md at e7e99ccf60a601ebcff6994a9ca29182dc6bfff0: error
- Check CLI activity for content/zh-cn/examples/controllers/fluentd-daemonset.yaml at ed23f394e2e63ddaafa64e1436121e9307444374: error
- Check CLI activity for content/en/docs/tasks/administer-cluster/guaranteed-scheduling-critical-addon-pods.md at ee85c6c6c687f0a411587d51092b8f996d3599ae: error
- Check CLI activity for content/ko/docs/reference/glossary/kube-controller-manager.md at eed4b02959205f3f6a2ef95ba25dfeae659e9937: error
- Check CLI activity for content/ko/docs/tutorials/kubernetes-basics/explore/explore-intro.html at eed4b02959205f3f6a2ef95ba25dfeae659e9937: error
- Check CLI activity for content/pl/docs/tutorials/kubernetes-basics/create-cluster/cluster-intro.html at f20afa3bd26b9d4a3d87975ccd8d0fe899dbc929: error
- Check CLI activity for content/pl/docs/tutorials/kubernetes-basics/explore/explore-intro.html at f20afa3bd26b9d4a3d87975ccd8d0fe899dbc929: error
- Check CLI activity for content/ko/docs/reference/glossary/kube-apiserver.md at f351718930dc83059879eb40ac30ab7914fbc809: error
- Check CLI activity for content/en/docs/tutorials/kubernetes-basics/deploy-app/deploy-intro.html at f381ec8dc3ac60f5afa9d928d76fe17737ff6d25: error
- Check CLI activity for content/en/docs/setup/production-environment/windows/user-guide-windows-containers.md at f4708197277f805c9d683d1dd730224083095c95: error
