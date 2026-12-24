# 仓库保护与贡献流程

适用仓库：`GU143312/minifact-llm`。主分支为 `main`。

## 主分支保护

2026-11-30 配置的保护规则如下，API 请求配置保存在 [branch-protection.json](../.github/branch-protection.json)：

- 修改通过 Pull Request 合入 `main`，管理员也受保护规则约束。
- 合入前必须通过 GitHub Actions 的 `unit-tests` 检查，且分支须包含最新的 `main`。检查绑定 GitHub Actions 应用 ID `15368`。
- 合入前须解决 PR 的未解决讨论。
- 禁止强制推送和删除 `main`。
- 当前不强制要求他人批准（批准数为 0），适应单人维护；PR、自动检查和讨论解决要求仍然生效。有稳定审阅者后可提高批准数；若存在已批准审阅，后续新提交会使旧批准失效。

这些是 GitHub 服务端设置，提交 JSON 文件本身不会自动启用或修改保护。配置只针对 `main`，不阻止向工作分支正常推送，也不会自动合并 PR。

有仓库管理员权限的维护者可以在仓库根目录使用 GitHub CLI 应用和查询配置：

```powershell
gh api --method PUT repos/GU143312/minifact-llm/branches/main/protection --input .github/branch-protection.json
gh api repos/GU143312/minifact-llm/branches/main/protection
```

PUT 会替换所管理的保护设置。重新应用前应查询线上配置、核对后来增加的规则，并更新版本化文件，避免覆盖他人的设置。不能用关闭保护或管理员绕过的方式处理检查失败。

字段含义参见 [GitHub 分支保护 API](https://docs.github.com/en/rest/branches/branch-protection#update-branch-protection)。

## 自动检查与日常提交

[tests 工作流](../.github/workflows/tests.yml) 在 push 和 pull_request 事件运行，保留稳定的 `unit-tests` 名称供保护规则引用。工作流只申请 `contents: read` 权限，单个任务超时为 15 分钟。

检查覆盖标注网页、Python 单测、各阶段数据集的构建一致性、结构校验和公开归档核对。CI 安装 CPU 版 PyTorch、Transformers 和约束解码依赖，不下载模型权重。缺少本地分词器或私人冻结记录的集成测试会明确跳过。完整推理需在实验环境另行运行。绿色 CI 只表示相应自动检查通过。

日常流程为：在工作分支修改，检查并提交所需文件，推送后创建或更新 PR；等待 `unit-tests` 通过并处理讨论后再合并。若 `main` 更新，先将其更新纳入工作分支并重新通过检查。不得把模型、缓存、私人标注文件或共享计划文档加入提交。
