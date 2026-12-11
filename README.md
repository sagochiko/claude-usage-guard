# claude-usage-guard

Claude Code の使用量が上限に近づいたら、枠が解除される時刻まで待ってから自動で続きを進めるフック。

Pro と Max の5時間枠を使い切ると、長い作業が途中で止まる。このフックはしきい値(既定 90%)を超えた時点でツール呼び出しの手前で眠り、解除時刻を過ぎたらそのまま再開する。眠っている間は何も実行されないので、トークンは減らない。

## 仕組み

Claude Code は使用量(`rate_limits`)をステータスラインのコマンドにだけ渡し、フックには渡さない。そこでステータスラインがファイルに書き出し、フックがそれを読む。

1. [`statusline-usage.py`](statusline-usage.py) が `rate_limits` を `~/.claude/usage/latest.json` に書く
2. [`usage-guard.py`](usage-guard.py) が PreToolUse でそのファイルを読む
3. 5時間枠か週次枠がしきい値以上なら、`resets_at` の30秒後まで sleep する
4. 解除を確かめたら exit 0 で通す

API は呼ばず、認証情報も読まない。Python 3 の標準ライブラリだけで動く。

## 導入

2つのファイルを `~/.claude/hooks/` に置く。

```sh
mkdir -p ~/.claude/hooks && cp usage-guard.py statusline-usage.py ~/.claude/hooks/
```

`~/.claude/settings.json` に次を足す。

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 ~/.claude/hooks/statusline-usage.py",
    "refreshInterval": 30
  },
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "*",
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/.claude/hooks/usage-guard.py",
            "timeout": 21600,
            "statusMessage": "Checking usage guard"
          }
        ]
      }
    ]
  }
}
```

`timeout` は秒で、待ち時間より長くする。短いと待っている途中でフックが打ち切られ、ツール呼び出しが進んでしまう。

すでに自分のステータスラインがあるなら、差し替えずに [`statusline-usage.py`](statusline-usage.py) の `write_latest()` を写して呼ぶ。

## 設定

しきい値は `settings.json` の `env` で変える。

```json
{
  "env": {
    "CLAUDE_USAGE_PAUSE_PERCENT": "95"
  }
}
```

一時的に無効にするには `CLAUDE_USAGE_GUARD=off claude` で起動する。

待った記録は `~/.claude/usage/guard.log` に残る。

## 制約

- Team と Enterprise には `rate_limits` が渡されないので動かない
- `rate_limits` はセッションの最初の応答のあとに現れる。それまでは素通しになる
- `latest.json` が30分以上更新されていないと、古い値で止めないよう素通しにする
- 週次枠は解除まで6時間以内のときだけ待つ。それより先のときは待たない
- 実行中の応答は止められない。止まるのは次のツール呼び出しの手前

## 似たツール

- [cc-usage-guard](https://github.com/codenote-net/cc-usage-guard) は同じくステータスライン経由で取り、しきい値でセッションを止める。再開は人が行う
- [cc-limit-guard](https://github.com/willyt3hwhale/cc-limit-guard) は API のレート制限ヘッダーを読み、解除まで sleep する
- [claude-session-budget](https://github.com/Star001-KR/claude-session-budget) はローカルの JSONL から使用量を推定する

## ライセンス

MIT
