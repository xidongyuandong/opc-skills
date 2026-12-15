# 计划格式与运行示例

以下示例处理两个来源的统计口径。批次由依赖决定。主控保留最终写入权，评审只读。将示例替换为实际需求和节点，任务目录及临时文件按当前工作区约定放置。

```json
{
  "task":"metrics", "version":"v1", "run":"run1",
  "criteria":{"A":"核实订单分母","B":"核实退款分母"},
  "nodes":[
    {"id":"orders","role":"订单分析","goal":"从订单表识别去重规则","inputs":["orders.csv"],"needs":[],"writes":[],"output":"订单口径","covers":["A"],"check":"列出字段和重复样例","stop":"字段缺失时返回缺口"},
    {"id":"refunds","role":"退款分析","goal":"从退款表核对时间窗口","inputs":["refunds.csv"],"needs":[],"writes":[],"output":"退款口径","covers":["B"],"check":"列出时间范围及边界记录","stop":"时区不明时停止计算"},
    {"id":"merge","role":"整合者","goal":"解释两个分母能否比较","inputs":[],"needs":["orders","refunds"],"writes":["out/report.md"],"output":"对比草稿","covers":["A","B"],"check":"逐项标记口径差异","stop":"不可比较时禁止合并数字"},
    {"id":"qc","role":"独立复核","goal":"按原要求复核草稿和两份来源结论","inputs":[],"needs":["orders","refunds","merge"],"writes":[],"output":"逐项复核结论","covers":["A","B"],"check":"逐项给出依据与通过或驳回","stop":"缺任一依据则驳回","review":true}
  ]
}
```

命令相对于本技能根目录执行。check 输出拓扑批次。packet 仅生成一份待派发说明，不读取资料，不运行计划中的命令。使用 `--model` 指定当前宿主允许的模型和强度。没有指定时主控在派发前补齐。脚本只向节点展示该节点的标准和直接上游的产物名。

```sh
python3 scripts/plan.py check plan.json
python3 scripts/plan.py packet plan.json orders --model 'host-selected'
```

- task、version、run、节点和标准标识用短英文、数字、下划线或连字符，避免泄露解法。inputs 填经过许可的最小资料标识，主控按固定版本映射。盲查只用初始资料，不能传带答案的标准或路径。
- needs 为直接依赖。output 是唯一交接名。writes 是相对于同一工作区的独占文件或目录，空数组表示只读。若 inputs 直接使用其他节点写入的相对路径，须声明该写入者为直接依赖。按实际物理路径检查软链、挂载别名、大小写及外部资源冲突，脚本只做保守的路径文本检查。
- covers 关联原验收项。每项至少由一个执行节点覆盖。末节点是唯一整合或复核节点，覆盖全部标准且所有节点可汇入其中。review 为 true 时必须依赖执行产物并且只读。独立复核是新实例，不能由原作者自证。
- 主控在调度前将每个直接依赖名替换或绑定为已验收的实际产物版本。派发记录至少保存任务、版本、批次、节点、包摘要、实例、实际输入摘要和状态。回传包含同一标识、产物、证据、验证、缺口与实际写入。只读工作可直接返回结构化结论。不得将执行者自报的通过状态当作主控核验。
