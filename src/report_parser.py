"""
Helpers for extracting scanner report text from uploaded files.
"""
from pathlib import Path
from typing import BinaryIO, Dict, List
import re
import xml.etree.ElementTree as ET
import pdfplumber


MAX_REPORT_CHARS = 50000
SUPPORTED_EXTENSIONS = {".txt", ".xml", ".html", ".htm", ".csv", ".nessus", ".nmap", ".pdf"}


def extract_report_text(file_obj: BinaryIO, filename: str) -> Dict:
    """Extract readable text from Nmap, Nessus, OpenVAS, PDF, or plain-text reports."""
    suffix = Path(filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            "Unsupported report type. Upload Nmap, Nessus, OpenVAS, TXT, XML, HTML, CSV, or PDF files."
        )

    if suffix == ".pdf":
        text_parts = []
        with pdfplumber.open(file_obj) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                if text.strip():
                    text_parts.append(text)
        text = "\n\n".join(text_parts)
    else:
        raw = file_obj.read()
        text = raw.decode("utf-8", errors="ignore")

    text = text.strip()
    if not text:
        raise ValueError("The uploaded report did not contain readable text.")

    report_type = detect_report_type(filename, text)
    findings = extract_scanner_findings(report_type, text)
    normalized_summary = format_findings_summary(findings)
    final_text = f"{normalized_summary}\n\nRAW REPORT:\n{text}" if normalized_summary else text

    return {
        "filename": filename,
        "report_type": report_type,
        "text": final_text[:MAX_REPORT_CHARS],
        "truncated": len(final_text) > MAX_REPORT_CHARS,
        "normalized_findings": findings[:100],
        "finding_count": len(findings),
    }


def detect_report_type(filename: str, text: str) -> str:
    """Best-effort scanner type detection."""
    name = (filename or "").lower()
    sample = text[:5000].lower()

    if ".nessus" in name or "<nessusclientdata" in sample or "<reporthost" in sample:
        return "Nessus"
    if "openvas" in name or "greenbone" in sample or "<report " in sample and "<result" in sample:
        return "OpenVAS"
    if ".nmap" in name or "<nmaprun" in sample or "nmap scan report" in sample:
        return "Nmap"
    if name.endswith(".pdf"):
        return "PDF report"
    return "Text report"


def extract_scanner_findings(report_type: str, text: str) -> List[Dict]:
    """Normalize common Nmap, Nessus, and OpenVAS fields into finding records."""
    if report_type in {"Nessus", "OpenVAS", "Nmap"} and text.lstrip().startswith("<"):
        try:
            root = ET.fromstring(_strip_xml_namespaces(text))
            if report_type == "Nessus":
                return _parse_nessus(root)
            if report_type == "OpenVAS":
                return _parse_openvas(root)
            if report_type == "Nmap":
                return _parse_nmap_xml(root)
        except ET.ParseError:
            pass

    if report_type == "Nmap" or "nmap scan report" in text.lower():
        return _parse_nmap_text(text)

    return _parse_generic_findings(text)


def format_findings_summary(findings: List[Dict]) -> str:
    """Create compact scanner evidence for retrieval and prompting."""
    if not findings:
        return ""

    lines = ["NORMALIZED SCANNER FINDINGS:"]
    for idx, finding in enumerate(findings[:100], 1):
        parts = [
            f"{idx}.",
            f"scanner={finding.get('scanner', 'unknown')}",
            f"host={finding.get('host', 'unknown')}",
            f"port={finding.get('port', 'n/a')}",
            f"service={finding.get('service', 'n/a')}",
            f"severity={finding.get('severity', 'INFO')}",
            f"name={finding.get('name', 'Finding')}",
        ]
        if finding.get("cve"):
            parts.append(f"cve={finding['cve']}")
        if finding.get("description"):
            parts.append(f"evidence={finding['description'][:240]}")
        lines.append(" ".join(parts))
    return "\n".join(lines)


def _strip_xml_namespaces(text: str) -> str:
    return re.sub(r'\sxmlns(:\w+)?="[^"]+"', "", text, count=1)


def _parse_nmap_xml(root: ET.Element) -> List[Dict]:
    findings = []
    for host in root.findall(".//host"):
        address_node = host.find("address")
        host_ip = address_node.attrib.get("addr", "unknown") if address_node is not None else "unknown"
        for port in host.findall(".//port"):
            state = port.find("state")
            if state is not None and state.attrib.get("state") not in {"open", "open|filtered"}:
                continue
            service = port.find("service")
            service_name = service.attrib.get("name", "unknown") if service is not None else "unknown"
            product = service.attrib.get("product", "") if service is not None else ""
            version = service.attrib.get("version", "") if service is not None else ""
            findings.append({
                "scanner": "Nmap",
                "host": host_ip,
                "port": f"{port.attrib.get('portid', '?')}/{port.attrib.get('protocol', 'tcp')}",
                "service": service_name,
                "severity": _infer_severity(f"{service_name} {product} {version}"),
                "name": f"Open {service_name} service",
                "description": f"{product} {version}".strip(),
            })
    return findings


def _parse_nmap_text(text: str) -> List[Dict]:
    findings = []
    current_host = "unknown"
    for line in text.splitlines():
        host_match = re.search(r"Nmap scan report for\s+(.+)$", line, re.IGNORECASE)
        if host_match:
            current_host = host_match.group(1).strip()
            continue
        port_match = re.match(r"^(\d+/(?:tcp|udp))\s+open\s+(\S+)\s*(.*)$", line.strip(), re.IGNORECASE)
        if port_match:
            service = port_match.group(2)
            evidence = port_match.group(3).strip()
            findings.append({
                "scanner": "Nmap",
                "host": current_host,
                "port": port_match.group(1),
                "service": service,
                "severity": _infer_severity(f"{service} {evidence}"),
                "name": f"Open {service} service",
                "description": evidence,
            })
    return findings


def _parse_nessus(root: ET.Element) -> List[Dict]:
    findings = []
    for host in root.findall(".//ReportHost"):
        host_name = host.attrib.get("name", "unknown")
        for item in host.findall("ReportItem"):
            severity = _nessus_severity(item.attrib.get("severity", "0"))
            findings.append({
                "scanner": "Nessus",
                "host": host_name,
                "port": item.attrib.get("port", "n/a"),
                "service": item.attrib.get("svc_name", "n/a"),
                "severity": severity,
                "name": item.attrib.get("pluginName", "Nessus finding"),
                "cve": _child_text(item, "cve"),
                "description": _child_text(item, "description") or _child_text(item, "synopsis"),
            })
    return findings


def _parse_openvas(root: ET.Element) -> List[Dict]:
    findings = []
    for result in root.findall(".//result"):
        name = _child_text(result, "name") or "OpenVAS finding"
        severity_score = _child_text(result, "severity")
        findings.append({
            "scanner": "OpenVAS",
            "host": _child_text(result, "host") or "unknown",
            "port": _child_text(result, "port") or "n/a",
            "service": "n/a",
            "severity": _severity_from_score(severity_score),
            "name": name,
            "cve": _extract_cve(ET.tostring(result, encoding="unicode")),
            "description": _child_text(result, "description") or _child_text(result, "threat"),
        })
    return findings


def _parse_generic_findings(text: str) -> List[Dict]:
    findings = []
    for line in text.splitlines():
        lowered = line.lower()
        if any(term in lowered for term in ["critical", "high", "medium", "low", "cve-", "vulnerability"]):
            findings.append({
                "scanner": "Generic",
                "host": "unknown",
                "port": "n/a",
                "service": "n/a",
                "severity": _infer_severity(line),
                "name": "Potential vulnerability evidence",
                "cve": _extract_cve(line),
                "description": line.strip(),
            })
    return findings[:100]


def _child_text(node: ET.Element, child_name: str) -> str:
    child = node.find(child_name)
    return (child.text or "").strip() if child is not None and child.text else ""


def _nessus_severity(value: str) -> str:
    return {"4": "CRITICAL", "3": "HIGH", "2": "MEDIUM", "1": "LOW", "0": "INFO"}.get(str(value), "INFO")


def _severity_from_score(value: str) -> str:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return _infer_severity(value or "")
    if score >= 9:
        return "CRITICAL"
    if score >= 7:
        return "HIGH"
    if score >= 4:
        return "MEDIUM"
    if score > 0:
        return "LOW"
    return "INFO"


def _infer_severity(text: str) -> str:
    lowered = (text or "").lower()
    if "critical" in lowered or "remote code execution" in lowered or "rce" in lowered:
        return "CRITICAL"
    if "high" in lowered or "exploit" in lowered or "unauthenticated" in lowered:
        return "HIGH"
    if "medium" in lowered or "outdated" in lowered or "weak" in lowered:
        return "MEDIUM"
    if "low" in lowered:
        return "LOW"
    return "INFO"


def _extract_cve(text: str) -> str:
    match = re.search(r"CVE-\d{4}-\d{4,7}", text or "", re.IGNORECASE)
    return match.group(0).upper() if match else ""
