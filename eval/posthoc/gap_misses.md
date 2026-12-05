# Would the spelling finder catch the missed translations?

Exploratory, post hoc. Recovery means the finder showed the translated passage containing the key line.

| Registered action | Rows | Recovered | Distinct spelling decisions | Recovered without a new spelling |
|---|---:|---:|---:|---:|
| No mention | 34 | 6 | 1 | 0 |
| Review | 98 | 0 | 0 | 0 |

## Simulated human decisions

The frozen before-line stands in for a person reading the passage. Row numbers follow Test 1 key order. Only approvals from the no-mention group enter the vocabulary copy.

| Registered action | Language | Old spelling | Rows covered | Test 1 row numbers |
|---|---|---|---:|---|
| No mention | ja | マスター | 6 | 152, 153, 156, 157, 158, 159 |
| Review | — | — | 0 | — |

## Leads outside the key

A shared revision and language contributes to both groups. The last column counts each passage once.

| Translated passage contains | No-mention searches | Review searches | Both groups combined |
|---|---:|---:|---:|
| Known missing local spelling | 3 | 0 | 3 |
| Another concept term | 5 | 0 | 5 |
| Neither | 1 | 1 | 2 |

<details><summary>Read every passage outside the key</summary>

<p><code>1ea8a1701c396913d9d644f3d0046678bea3e8ba content/ja/docs/concepts/architecture/nodes.md (lines 149-152)</code> · known missing local spelling</p>
<p>Translation</p><pre>特定のアベイラビリティーゾーン内のノードのステータスが異常になると、ノード排除の挙動が変わります。ノードコントローラーは、ゾーン内のノードの何%が異常（NodeReady条件がConditionUnknownまたはConditionFalseである）であるかを同時に確認します。
異常なノードの割合が少なくとも `--healthy-zone-threshold`に設定した値を下回る場合（デフォルトは0.55）であれば、退役率は低下します。クラスターが小さい場合（すなわち、 `--large-cluster-size-threshold`の設定値よりもノード数が少ない場合。デフォルトは50）、退役は停止し、そうでない場合、退役率は秒間で`--secondary-node-eviction-rate`の設定値（デフォルトは0.01）に減少します。
これらのポリシーがアベイラビリティーゾーンごとに実装されているのは、1つのアベイラビリティーゾーンがマスターから分割される一方、他のアベイラビリティーゾーンは接続されたままになる可能性があるためです。
クラスターが複数のクラウドプロバイダーのアベイラビリティーゾーンにまたがっていない場合、アベイラビリティーゾーンは1つだけです（クラスター全体）。</pre>
<p>English source</p><pre>The node eviction behavior changes when a node in a given availability zone
becomes unhealthy. The node controller checks what percentage of nodes in the zone
are unhealthy (NodeReady condition is ConditionUnknown or ConditionFalse) at
the same time. If the fraction of unhealthy nodes is at least
`--unhealthy-zone-threshold` (default 0.55) then the eviction rate is reduced:
if the cluster is small (i.e. has less than or equal to
`--large-cluster-size-threshold` nodes - default 50) then evictions are
stopped, otherwise the eviction rate is reduced to
`--secondary-node-eviction-rate` (default 0.01) per second. The reason these
policies are implemented per availability zone is because one availability zone
might become partitioned from the master while the others remain connected. If
your cluster does not span multiple cloud provider availability zones, then
there is only one availability zone (the whole cluster).</pre>

<p><code>1ea8a1701c396913d9d644f3d0046678bea3e8ba content/ja/docs/concepts/architecture/nodes.md (lines 154-157)</code> · known missing local spelling</p>
<p>Translation</p><pre>ノードを複数のアベイラビリティゾーンに分散させる主な理由は、1つのゾーン全体が停止したときにワークロードを正常なゾーンに移動できることです。
したがって、ゾーン内のすべてのノードが異常である場合、ノードコントローラーは通常のレート `--node-eviction-rate`で退役します。
コーナーケースは、すべてのゾーンが完全にUnhealthyである（すなわち、クラスタ内にHealthyなノードがない）場合です。
このような場合、ノードコントローラーはマスター接続に問題があると見なし、接続が回復するまですべての退役を停止します。</pre>
<p>English source</p><pre>A key reason for spreading your nodes across availability zones is so that the
workload can be shifted to healthy zones when one entire zone goes down.
Therefore, if all nodes in a zone are unhealthy then the node controller evicts at
the normal rate of `--node-eviction-rate`.  The corner case is when all zones are
completely unhealthy (i.e. there are no healthy nodes in the cluster). In such a
case, the node controller assumes that there&#x27;s some problem with master
connectivity and stops all evictions until some connectivity is restored.</pre>

<p><code>2bdd12a88eca9f35d7e2aea3c8c4e20bdb48b17f content/fr/docs/concepts/architecture/nodes.md (lines 54-55)</code> · neither</p>
<p>Translation</p><pre>La condition de noeud est représentée sous la forme d&#x27;un objet JSON.
Par exemple, la réponse suivante décrit un nœud sain.</pre>
<p>English source</p><pre>After you create a Node {{&lt; glossary_tooltip text=&quot;object&quot; term_id=&quot;object&quot; &gt;}},
or the kubelet on a node self-registers, the control plane checks whether the new Node object
is valid. For example, if you try to create a Node from the following JSON manifest:</pre>

<p><code>6b4712e47d81a53caddf8428c9e0c781f0fc0e02 content/ja/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm.md (lines 111-113)</code> · another concept term</p>
<p>Translation</p><pre>The control-plane node is the machine where the control plane components run, including
etcd (the cluster database) and the API server (which the kubectl CLI
communicates with).</pre>
<p>English source</p><pre>The control-plane node is the machine where the control plane components run, including
etcd (the cluster database) and the API server (which the kubectl CLI
communicates with).</pre>

<p><code>6b4712e47d81a53caddf8428c9e0c781f0fc0e02 content/ja/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm.md (lines 151-154)</code> · another concept term</p>
<p>Translation</p><pre>`kubeadm init` first runs a series of prechecks to ensure that the machine
is ready to run Kubernetes. These prechecks expose warnings and exit on errors. `kubeadm init`
then downloads and installs the cluster control plane components. This may take several minutes.
The output should look like:</pre>
<p>English source</p><pre>`kubeadm init` first runs a series of prechecks to ensure that the machine
is ready to run Kubernetes. These prechecks expose warnings and exit on errors. `kubeadm init`
then downloads and installs the cluster control plane components. This may take several minutes.
The output should look like:</pre>

<p><code>6b4712e47d81a53caddf8428c9e0c781f0fc0e02 content/ja/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm.md (lines 639-640)</code> · another concept term</p>
<p>Translation</p><pre>The kubeadm CLI tool of version vX.Y may deploy clusters with a control plane of version vX.Y or vX.(Y-1).
kubeadm CLI vX.Y can also upgrade an existing kubeadm-created cluster of version vX.(Y-1).</pre>
<p>English source</p><pre>The kubeadm CLI tool of version vX.Y may deploy clusters with a control plane of version vX.Y or vX.(Y-1).
kubeadm CLI vX.Y can also upgrade an existing kubeadm-created cluster of version vX.(Y-1).</pre>

<p><code>6b4712e47d81a53caddf8428c9e0c781f0fc0e02 content/ja/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm.md (lines 647-647)</code> · another concept term</p>
<p>Translation</p><pre>These resources provide more information on supported version skew between kubelets and the control plane, and other Kubernetes components:</pre>
<p>English source</p><pre>These resources provide more information on supported version skew between kubelets and the control plane, and other Kubernetes components:</pre>

<p><code>6b4712e47d81a53caddf8428c9e0c781f0fc0e02 content/ja/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm.md (lines 658-658)</code> · another concept term</p>
<p>Translation</p><pre>Multiplatform container images for the control plane and addons are also supported since v1.12.</pre>
<p>English source</p><pre>Multiplatform container images for the control plane and addons are also supported since v1.12.</pre>

<p><code>7874c4d53653acbfe8e39d03bea71ebee29d5a23 content/ja/docs/concepts/overview/components.md (lines 1-8)</code> · neither</p>
<p>Translation</p><pre>---
title: Kubernetesのコンポーネント
content_type: concept
weight: 20
card: 
  name: concepts
  weight: 20
---</pre>
<p>English source</p><pre>---
reviewers:
- lavalamp
title: Kubernetes Components
content_type: concept
description: &gt;
  A Kubernetes cluster consists of the components that represent the control plane
  and a set of machines called nodes.
weight: 20
card: 
  name: concepts
  weight: 20
---</pre>

<p><code>7874c4d53653acbfe8e39d03bea71ebee29d5a23 content/ja/docs/concepts/overview/components.md (lines 29-30)</code> · known missing local spelling</p>
<p>Translation</p><pre>マスターコンポーネントはクラスター内のどのマシンでも実行できますが、シンプルにするため、セットアップスクリプトは通常、すべてのマスターコンポーネントを同じマシンで起動し、そのマシンではユーザーコンテナを実行しません。
マルチマスター VMセットアップの例については、[高可用性クラスターの構築](/docs/admin/high-availability/) を参照してください。</pre>
<p>English source</p><pre>Control plane components can be run on any machine in the cluster. However,
for simplicity, set up scripts typically start all control plane components on
the same machine, and do not run user containers on this machine. See
[Building High-Availability Clusters](/docs/admin/high-availability/) for an example multi-master-VM setup.</pre>

</details>

[Inspect the passage matches, matched terms, and coordinates for each Test 1 row in the two groups](gap_misses.json).

## After approval

| Registered action | Rename | Review | Keep or unrelated | No mention |
|---|---:|---:|---:|---:|
| No mention | 5 | 19 | 0 | 10 |
| Review | 0 | 98 | 0 | 0 |

| Test 1 micro recall | Hits / rows |
|---|---:|
| Registered | 69/202 (34.2%) |
| After simulated approval | 74/202 (36.6%) |

The [earlier sensitivity analysis](../results/scores.md) scored 75/202 with the whole observed vocabulary. Here the current product uses only additions traced to recovered no-mention rows. The product has also changed since registration.

Test 2 predictions were byte-identical across 36 English documents at their contributor parents.

Code revision `de968a5ad1af7277c07544ae605fa4ada338710a`. Fresh stores took 16.098 s in total. Finder calls took 0.633 s.
