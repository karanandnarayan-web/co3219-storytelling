# CO3219 storytelling cluster: starter

Placeholder agents that prove the cluster works end to end. One image (`app/agent.py`)
runs four roles chosen by `AGENT_NAME`. A request flows
plot -> character -> dialogue -> refinement and each agent adds a `trace` entry showing
which node handled it. Replace `run_stage()` with real logic later.

Cluster: 3 nodes (plot-node, character-node, writing-node) on Azure Spain Central.
Refinement shares writing-node because the subscription quota allows only 3 VMs.

## 1. Publish the image (once)
1. Create a GitHub repo, push this folder to `main`. The `build-image` workflow builds and pushes
   `ghcr.io/<owner>/story-agent:v1`.
2. On GitHub: Packages -> story-agent -> Package settings -> set visibility to **Public**
   (so the cluster can pull without credentials; keep real secrets out of the image).

## 2. Label the nodes (once)
```powershell
$k="$env:USERPROFILE\.ssh\co3219_azure"
ssh -i $k azureuser@68.221.142.135 "sudo kubectl label node plot-node agent=plot --overwrite; sudo kubectl label node character-node agent=character --overwrite; sudo kubectl label node writing-node agent=dialogue --overwrite"
```

## 3. Deploy
```powershell
$owner = "your-github-username-lowercase"
(Get-Content k8s\agents.yaml) -replace 'OWNER',$owner | Set-Content k8s\agents.rendered.yaml
scp -i $k k8s\agents.rendered.yaml azureuser@68.221.142.135:/tmp/agents.yaml
ssh -i $k azureuser@68.221.142.135 "sudo kubectl apply -f /tmp/agents.yaml; sudo kubectl get pods -o wide"
```

## 4. Test one story request
```powershell
ssh -i $k azureuser@68.221.142.135 "sudo kubectl run curl --rm -i --restart=Never --image=curlimages/curl -- curl -s -X POST -H 'Content-Type: application/json' -d '{\"prompt\":\"a lighthouse keeper\"}' http://plot-agent:8080/story"
```
Expected: JSON with plot, characters, dialogue, final and a `trace` listing all four agents and their nodes.

## Notes
- SSH and the K8s API only allow the admin IP in NSG `plot-node-nsg`. Update that rule if your IP changes.
- Keep API keys in a Kubernetes Secret, never in the repo. `.gitignore` already excludes keys and kubeconfigs.
