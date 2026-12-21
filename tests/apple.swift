import Foundation
import Security

// Consume a JSON export on stdin. Never add test identities to a keychain.
let input = FileHandle.standardInput.readDataToEndOfFile()
let data = try JSONSerialization.jsonObject(with: input) as! [String:String]
let raw = Data(base64Encoded:data["data"]!)!
let profile = try PropertyListSerialization.propertyList(from:raw,format:nil) as! [String:Any]
let parts = profile["PayloadContent"] as! [[String:Any]]
let cert = parts.first { $0["PayloadType"] as? String == "com.apple.security.pkcs12" }!
let p12 = cert["PayloadContent"] as! Data
let options = [kSecImportExportPassphrase as String:data["password"]!,kSecImportToMemoryOnly as String:true] as [String:Any]
var result:CFArray?
let code = SecPKCS12Import(p12 as CFData,options as CFDictionary,&result)
print("SecPKCS12Import status", code, "items", result.map {CFArrayGetCount($0)} ?? 0)
if code != errSecSuccess || result == nil || CFArrayGetCount(result!) == 0 {exit(1)}
