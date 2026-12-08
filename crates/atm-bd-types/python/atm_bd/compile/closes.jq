[scan("```[a-z]*\n([\\s\\S]*?)```")[0] | scan("atm task close[^\n]*") | capture("--template (?:plugins/[^/]+/)?(?<t>\\S+).*--vars '(?<v>[^']*)'") | [.t, (.v | fromjson)]][]
