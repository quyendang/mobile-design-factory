# Mobbin access before reference collection

Apply this step to real research in all modes, including a new app. Use the same project path on every command. Never run a sample replay to bypass this step.

1. Read `mdf next --json`. Complete any pending brief approval first. If `workflow.mobbin.status` is `skipped`, honor that decision without contacting Mobbin. If the user already explicitly opted out for this research, go straight to the skip command below. If a prior question is pending, use the user's reply or ask and wait. Do not repeat paid requests on resume.
2. Discover the current host's Mobbin MCP tools, including deferred tools. Look for the Mobbin server's `search_screens` tool. Check the host's MCP connection and authentication status. In Codex use the tools available to this session. In Claude Code or Claude Desktop Code use the current local session's MCP tools and connection manager. A skill, a plugin folder, an installed server, another host's session or a past successful run cannot establish access.
3. When the tool is missing, distinguish a disabled or absent integration from a disconnected account. If the host gives no reliable reason, report `unavailable`. When an explicit authentication error is visible, report `login`. Never inspect token files, request passwords or ask the user to paste credentials into chat.
4. If tools are present, use a permitted non-billable status check when available. Otherwise use the first real, authorized Standard search as the live access check. Ask before a request that could consume credits. Use a generic query from the plan, without project identifiers, private text or uploads. Do not run a throwaway search, inspect unrelated collections or silently switch to the web. Reuse the returned screens. Follow provider rules for exact notices, links and credit restrictions.
5. Record the outcome with the latest runId and revision. Never pass the provider response, raw error, token, account name or signed URL to the CLI.

```sh
mdf mobbin check --result RESULT --run ID --revision N
```

| RESULT | Observation | Ask the user in their language |
| --- | --- | --- |
| missing | MCP absent or disabled | Install or enable Mobbin MCP, or skip it and use other sources? |
| login | Sign-in required or expired | Sign in or reconnect, or skip Mobbin and use other sources? |
| plan | Provider denies access under this plan | Switch to an eligible account, or skip Mobbin and use other sources? |
| credits | Quota or credits exhausted | Wait or change accounts, or skip Mobbin and use other sources? |
| unavailable | Connection failed or uncertain | Check the connection again, or skip Mobbin and use other sources? |
| no-results | No usable screens for this task | Try a different query, or skip Mobbin and use other sources? |
| ready | Live search returned a relevant screen that you inspected | Continue with the observed screen and any other useful references. |

For any unresolved result, stop and ask. Do not treat an ambiguous answer as consent. When installation is chosen, use the [official setup](https://mobbin.com/mcp) for this host only. When login is chosen, let the user complete the host's sign-in flow. Never change plans or purchase credits. If the host needs a restart, resume the same run afterward. Rediscover tools, recheck access and report the actual outcome at the latest revision. Installing or logging in alone does not complete this step.

If the user explicitly chooses to skip, read the current runId and revision again, ensure they still match the research being discussed, then run the following.

```sh
mdf mobbin skip --confirmed --run ID --revision N
```

Use official guidance such as Apple HIG or Material Design, public product screenshots and authorized local images. Inspect real product evidence, explain coverage gaps and mark Mobbin as skipped. Never claim an unseen source. If evidence is insufficient, stay at research. A new run or `mdf rerun research` starts a fresh decision.

When ready, include at least one inspected Mobbin screen with its canonical URL in `mdf references`. If access fails before submission, report the new failure and wait. Always follow [the evidence contract](workflow.md).
