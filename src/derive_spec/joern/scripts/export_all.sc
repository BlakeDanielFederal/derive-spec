// derive-spec: single-pass export of everything the Python side needs from the CPG.
//
//   joern --script export_all.sc --param cpgFile=<cpg.bin> --param out=<raw.json> [--param maxFlows=<n>]
//
// Output is intentionally "raw": Joern node fields with minimal shaping. derive_spec.index normalizes it
// into the versioned index format, so Joern API drift stays contained in this file and the normalizer.

import java.nio.file.{Files, Paths}
import java.nio.charset.StandardCharsets
import io.shiftleft.semanticcpg.language._
import io.joern.dataflowengineoss.language._
import io.joern.dataflowengineoss.queryengine.EngineContext

def opt(i: Option[Int]): ujson.Value = i.map(v => ujson.Num(v)).getOrElse(ujson.Null)

def annotations(as: Iterator[io.shiftleft.codepropertygraph.generated.nodes.Annotation]): ujson.Arr =
  ujson.Arr.from(as.map(a => ujson.Obj("name" -> a.name, "fullName" -> a.fullName, "code" -> a.code, "line" -> opt(a.lineNumber))).toList)

def node(n: io.shiftleft.codepropertygraph.generated.nodes.AstNode): ujson.Obj = {
  val method = n match {
    case c: io.shiftleft.codepropertygraph.generated.nodes.CfgNode => c.method.fullName
    case _ => ""
  }
  ujson.Obj("id" -> n.id().toString, "line" -> opt(n.lineNumber), "code" -> n.code.take(300), "label" -> n.label,
    "method" -> method)
}

@main def exec(cpgFile: String, out: String, maxFlows: Int = 50, flows: Boolean = true, methodsFile: String = ""): Unit = {
  // Load directly instead of importCpg (no Joern workspace, no copy of the CPG). DefaultOverlays applies the
  // base/callgraph/dataflow overlays when a frontend was run standalone, and skips ones already present.
  val cpg = io.joern.joerncli.DefaultOverlays.create(cpgFile)
  implicit val engineContext: EngineContext = EngineContext()

  // Pass 2 support: restrict data-flow computation to the methods listed in methodsFile; `flows=false` skips
  // data flow entirely (fast structural pass for whole-repo scans).
  val methodFilter: Set[String] =
    if (methodsFile.isEmpty) Set.empty
    else new String(Files.readAllBytes(Paths.get(methodsFile)), StandardCharsets.UTF_8).split("\\s+").filter(_.nonEmpty).toSet

  val methods = cpg.method.isExternal(false).filterNot(_.name.startsWith("<operator>")).l.map { m =>
    val calls = m.call.filterNot(_.name.startsWith("<operator>")).l
    val params = m.parameter.l
    val sinks = m.call.filterNot(c => c.name.startsWith("<operator>") && c.name != "<operator>.throw").argument.l
    val flowsOut =
      if (!flows || !methodFilter.isEmpty && !methodFilter.contains(m.fullName) || params.isEmpty || sinks.isEmpty)
        List.empty
      else
        sinks.reachableByFlows(params).l.take(maxFlows).map { p =>
          ujson.Obj("path" -> ujson.Arr.from(p.elements.map(node)))
        }
    ujson.Obj(
      "id" -> m.id().toString,
      "fullName" -> m.fullName,
      "name" -> m.name,
      "signature" -> m.signature,
      "filename" -> m.filename,
      "line" -> opt(m.lineNumber),
      "lineEnd" -> opt(m.lineNumberEnd),
      "typeDecl" -> m.definingTypeDecl.fullName.headOption.getOrElse(""),
      "modifiers" -> ujson.Arr.from(m.modifier.modifierType.l),
      "annotations" -> annotations(m.annotation),
      "params" -> ujson.Arr.from(params.map { p =>
        ujson.Obj(
          "name" -> p.name,
          "type" -> p.typeFullName,
          "index" -> p.index,
          "annotations" -> annotations(p.annotation)
        )
      }),
      "calls" -> ujson.Arr.from(calls.map { c =>
        ujson.Obj(
          "id" -> c.id().toString,
          "name" -> c.name,
          "methodFullName" -> c.methodFullName,
          "dispatch" -> c.dispatchType,
          "line" -> opt(c.lineNumber),
          "code" -> c.code.take(300),
          "receiverType" -> c.receiver.headOption.map(_.evalType.headOption.getOrElse("")).getOrElse(""),
          "callees" -> ujson.Arr.from(c.callee.filterNot(_.isExternal).fullName.l.distinct)
        )
      }),
      "controls" -> ujson.Arr.from(m.controlStructure.l.map { cs =>
        ujson.Obj(
          "id" -> cs.id().toString,
          "type" -> cs.controlStructureType,
          "line" -> opt(cs.lineNumber),
          "code" -> cs.code.take(300)
        )
      }),
      "returns" -> ujson.Arr.from(m.ast.isReturn.l.map(r => ujson.Obj("id" -> r.id().toString, "line" -> opt(r.lineNumber), "code" -> r.code.take(300)))),
      "literals" -> ujson.Arr.from(m.literal.l.map(l => ujson.Obj("line" -> opt(l.lineNumber), "code" -> l.code.take(300), "type" -> l.typeFullName))),
      "flows" -> ujson.Arr.from(flowsOut)
    )
  }

  val types = cpg.typeDecl.isExternal(false).l.map { t =>
    ujson.Obj(
      "fullName" -> t.fullName,
      "name" -> t.name,
      "filename" -> t.filename,
      "line" -> opt(t.lineNumber),
      "code" -> t.code.take(300),
      "inherits" -> ujson.Arr.from(t.inheritsFromTypeFullName.l),
      "modifiers" -> ujson.Arr.from(t.modifier.modifierType.l),
      "annotations" -> annotations(t.annotation),
      "members" -> ujson.Arr.from(t.member.l.map { mem =>
        ujson.Obj(
          "name" -> mem.name,
          "type" -> mem.typeFullName,
          "line" -> opt(mem.lineNumber),
          "modifiers" -> ujson.Arr.from(mem.modifier.modifierType.l),
          "annotations" -> annotations(mem.astChildren.isAnnotation)
        )
      })
    )
  }

  val doc = ujson.Obj(
    "meta" -> ujson.Obj(
      "language" -> cpg.metaData.language.headOption.getOrElse(""),
      "root" -> cpg.metaData.root.headOption.getOrElse("")
    ),
    "methods" -> ujson.Arr.from(methods),
    "types" -> ujson.Arr.from(types)
  )
  Files.writeString(Paths.get(out), ujson.write(doc, indent = 1), StandardCharsets.UTF_8)
  cpg.close()
  println(s"derive-spec export: ${methods.size} methods, ${types.size} types -> $out")
}
