/** The security profile does not register upstream's meta tools. */
export function toolHint(name: string, args: string): string {
  if (["get_admin_rule", "get_law_text", "compare_old_new", "verify_citations"].includes(name)) {
    return `${name}({${args}})`
  }
  return "국가법령정보센터에서 해당 시점의 원문과 연혁 확인"
}
