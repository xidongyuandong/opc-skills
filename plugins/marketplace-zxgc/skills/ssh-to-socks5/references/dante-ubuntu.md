# Ubuntu 上部署 Dante SOCKS5

这条路径在 Ubuntu 24.04、Dante 1.4.3、systemd 和独立 PAM 密码文件上经过真实服务端验证。发行版、认证模块与 unit 设置以现场实际版本为准。

## 安装、配置和启动

1. 检查包候选、端口和现有 Dante。已运行的服务先复验需求范围与当前配置；发现端口或托管路径冲突时先定位归属。首次安装前保存拟改文件、包状态、监听、服务启用状态和相关入站规则。若使用 APT，先通过模拟确认变更范围。
2. 对全新安装，可在安装 `dante-server` 和 `libpam-pwdfile` 前临时 mask 本任务要创建的 `danted.service`，避免安装钩子抢先启动默认配置。包安装时若报告 preset 失败，核对提示是否由这个临时 mask 造成。已存在的服务、mask 和启用状态保留在基线。
3. 启用 `pam.username`，为代理创建专用 PAM 服务名及只包含代理用户哈希的密码文件。先核对目标构建支持 PAM。按示例使用 `pam_pwdfile.so` 时，认证由该文件承担，`account required pam_permit.so` 仅用于这个独立 PAM stack。密码文件和父目录使用最小权限（例如 root 所有且分别为 0600、0700）。在已获准写入的私有资料中交付明文代理密码。SOCKS5 的标准用户名密码交换本身为明文，按已授权的接入范围和传输要求选择接入路径。[Dante PAM 文档](https://www.inet.no/dante/doc/1.4.x/config/auth_pam.html) · [RFC 1929](https://www.rfc-editor.org/rfc/rfc1929.html)
4. 把入站绑定到实际接口地址和指定端口，出站绑定到能到达预期出口的接口或 IPv4。NAT 环境下核对宿主监听和外部端口映射。来源白名单有明确要求时在相应入口实施最小范围规则。UFW 是否启用是现场证据，采用哪个防火墙以及是否改变只看授权和实际需求。需要限制对本机、链路本地或私网的访问时，在通过规则前写清 SOCKS 目的地址拒绝策略。
5. 首次启动前用目标二进制执行 `danted -V -f /etc/danted.conf`，通过后解除由本次设置的 mask，再按授权启用 systemd。依次检查 `systemctl is-active danted.service`、`systemctl is-enabled danted.service` 和实际监听进程，留出合理启动时间。服务重启与机器重启按实际执行和复验记录。[Ubuntu danted 手册](https://manpages.ubuntu.com/manpages/noble/man8/danted.8.html)

下方为 IPv4/TCP 的配置片段。替换文档地址，并补全场景要求的拒绝网段和源地址。将 SSH 与代理认证分开配置。PAM 服务名须与对应的专用 PAM 文件匹配。

```text
logoutput: syslog
internal: 198.51.100.10 port = 18084
external: 198.51.100.10
clientmethod: none
socksmethod: pam.username
user.privileged: root
user.notprivileged: nobody

client pass {
    from: 192.0.2.0/24 to: 198.51.100.10/32
    pam.servicename: danted-proxy
}

socks block { from: 0.0.0.0/0 to: 127.0.0.0/8 }
socks block { from: 0.0.0.0/0 to: 169.254.0.0/16 }
socks pass {
    from: 192.0.2.0/24 to: 0.0.0.0/0
    command: connect
    protocol: tcp
    proxyprotocol: socks_v5
    socksmethod: pam.username
    pam.servicename: danted-proxy
}
```

与上述服务名对应的示例 PAM 文件为 `/etc/pam.d/danted-proxy`。根据实际模块能力生成凭证哈希，采用 `用户名:哈希` 记录写入专用文件。公开样例只写文件结构。

```text
auth    required pam_pwdfile.so pwdfile=/etc/danted-proxy/passwd
account required pam_permit.so
```

## 仅旋转用户名或密码

先查当前认证链真正读取哪个凭证文件、现有条目及文件校验清单。单改用户名时复用原代理密码哈希，把新内容写入同目录的受限临时文件，再原子替换。若用覆盖校验清单保护回滚，将相应条目与凭证快照一起更新。保留其他用户条目。用户名即使叫 `root`，也作为代理密码文件的独立标签使用。

完成后用新凭证发起正常 HTTPS 请求，并验证旧用户名加原密码、正确用户名加错误密码均被拒绝。先尝试用请求复验凭证生效，确有读取缓存或服务加载要求时按授权执行最小 reload/restart。以复验成功的账号更新私有连接记录。

## 公网验收与故障定位

| 观察 | 下一步 |
| --- | --- |
| SSH 成功，外部 TCP 超时或拒绝 | 从实际访问来源检查监听绑定、主机规则、云入站和 NAT 映射，逐层验证 |
| 正确凭证也在 CONNECT 被拒绝 | 核实 PAM 服务名、模块是否可用、密码文件属主/权限和哈希，以及目标地址是否命中拒绝规则 |
| 错误凭证在 RFC 1929 子协商返回成功 | 继续发送一个受控的公网 HTTPS 目标 CONNECT。成功建立是失败路径，显式规则拒绝才是通过 |
| 只有 CONNECT 超时或普通网络故障 | 先验证正确凭证到同一目标能否通过，收集 SOCKS 返回码或日志。将错误凭证是否被拒绝记录为未判定 |
| HTTPS 成功但 IP 与预期不同 | 比较远端默认出网、Dante 外部绑定、NAT 或上游链，按实际返回 IP 交付或定位 |
| 服务 active，开机策略未知 | 查看实际 unit 的启用状态。验证启动时保留 PID 或服务日志，按本次测试范围描述 |

匿名方式要到方法选择阶段实测。PAM 子协商成功后，仍须依据 SOCKS5 CONNECT 回复判断转发资格。关于方法选择、CONNECT 和回复码，见 [RFC 1928](https://www.rfc-editor.org/rfc/rfc1928.html)。

## 新开机器的安装锁

新开或刚重启的 Ubuntu 云机，首启后 `apt.systemd.daily` 会立刻跑全量 unattended-upgrade，可能持有 dpkg 锁 20~40 分钟。装包前先用 `fuser /var/lib/dpkg/lock-frontend` 和 `pgrep -f unattended-upgrade` 检查。被占用时在本机侧循环等待，每次重新建立 SSH 连接检查一次，不在单条远端会话里长时间等待：升级 openssh-server 会重启 sshd，切断该会话，看起来像机器重启（用 `uptime -s`、`last -x reboot` 区分）。不要 kill 或 stop 升级进程，以免留下半配置的 dpkg、内核或 openssh。升级完成后若存在 `/var/run/reboot-required`，交给用户决定是否重启。装包失败时，本次设置的 `danted.service` mask 会保留，重跑时解除，并在报告中写明。

## 批量多台

多台按单机流程并行：先并行采集基线，再并行部署。部署脚本从本机接口读取地址写入配置，主机防火墙仅在已启用时放行代理端口，代理凭证逐台在远端生成。失败的主机单独跟进（例如上节的安装锁），其余主机照常做外部正反验证。每台都核对实测出口和地理/ASN 信息，不抽样推断。若主机来自用户的凭证或服务器清单文件，把验证通过的链接写到该主机原条目下方：保留原 SSH 行，写入前快照，写入后 diff 确认只新增。结束时删除本机临时保存的主机密码与链接文件。

## 按本次差量回滚

优先停止本次新启用的服务入口，再恢复本次凭证、配置和端口规则。已有服务按原运行和启用状态恢复。只在依赖模拟仍局限本次新增包时卸载，移除临时 mask 前确认它是本次设置的。凭证变更单独保留原认证文件和原管理校验清单。回滚后复核相关监听、软件包、凭证和 SSH 可达性。
