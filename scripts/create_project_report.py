from pathlib import Path
import csv
import math
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'NBodyForge_Project_Report.docx'
FIG = ROOT / 'docs' / 'figures'
FIG.mkdir(parents=True, exist_ok=True)

def read_csv(name):
    with (ROOT / 'results' / name).open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))

ladder = read_csv('quick_ladder.csv')
scaling = read_csv('strong_scaling.csv')
crossover = read_csv('bh_crossover.csv')
theta_data = read_csv('bh_theta.csv')
accuracy = read_csv('engine_accuracy.csv')
by_engine = {r['engine']: r for r in ladder}

def set_cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd'); shd.set(qn('w:fill'), fill); tcPr.append(shd)

def set_cell_margins(cell, top=70, start=90, bottom=70, end=90):
    tc = cell._tc; tcPr = tc.get_or_add_tcPr(); mar = OxmlElement('w:tcMar')
    for edge, value in [('top', top), ('start', start), ('bottom', bottom), ('end', end)]:
        node = OxmlElement('w:' + edge); node.set(qn('w:w'), str(value)); node.set(qn('w:type'), 'dxa'); mar.append(node)
    tcPr.append(mar)

def make_chart_files():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.titlesize':12})
    labels = ['E0','E1','E2','E3','E4','E5','E6','E7','E8','E9','E10','E11']
    times = [float(by_engine[e]['seconds_median'])*500 for e in labels]
    fig, ax = plt.subplots(figsize=(8.2,3.6))
    colors = ['#738096' if e not in ('E6','E7') else ('#e89538' if e=='E6' else '#31a887') for e in labels]
    bars=ax.bar(labels,times,color=colors); ax.set_ylabel('Milliseconds per step (median)')
    ax.set_title('Engine ladder at N = 13,000 (two steps; standalone benchmark)')
    ax.grid(axis='y',alpha=.22); ax.set_axisbelow(True)
    for b,v in zip(bars,times): ax.text(b.get_x()+b.get_width()/2,v+max(times)*.018,f'{v:.1f}',ha='center',fontsize=8)
    fig.tight_layout(); fig.savefig(FIG/'report_engine_ladder.png',dpi=180); plt.close(fig)

    fig, ax=plt.subplots(figsize=(7.4,3.5))
    for engine,color,marker in [('E2','#e89538','o'),('E5','#2878b5','s'),('E11','#31a887','^')]:
        rows=[r for r in scaling if r['engine']==engine]
        ax.plot([int(r['threads']) for r in rows],[float(r['seconds_median'])*500 for r in rows],marker=marker,label=engine,color=color,linewidth=2)
    ax.set_xlabel('Threads'); ax.set_ylabel('Milliseconds per step (median)')
    ax.set_title('Strong-scaling measurements (fixed N for each engine series)')
    ax.grid(alpha=.25); ax.legend(title='Engine'); fig.tight_layout()
    fig.savefig(FIG/'report_strong_scaling.png',dpi=180); plt.close(fig)

    fig,ax=plt.subplots(figsize=(7.4,3.5))
    for engine,color,marker in [('E5','#2878b5','o'),('E11','#31a887','s')]:
        rows=[r for r in crossover if r['engine']==engine]
        ax.plot([int(r['N']) for r in rows],[float(r['seconds_median'])*500 for r in rows],marker=marker,label=engine,color=color,linewidth=2)
    ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xlabel('Particle count N (log scale)'); ax.set_ylabel('Milliseconds per step (log scale)')
    ax.set_title('Measured brute-force and Barnes–Hut comparison (θ = 0.5)')
    ax.grid(alpha=.25,which='both'); ax.legend(); fig.tight_layout()
    fig.savefig(FIG/'report_barnes_hut.png',dpi=180); plt.close(fig)

    rows=theta_data
    fig,ax=plt.subplots(figsize=(7.4,3.5))
    ax.plot([float(r['theta']) for r in rows if r['engine']=='E11'],[float(r['force_rms_error_pct']) for r in rows if r['engine']=='E11'],marker='o',color='#7a59a3',linewidth=2)
    ax.set_xlabel('Opening angle θ'); ax.set_ylabel('RMS force error (%)')
    ax.set_title('Barnes–Hut accuracy as the opening angle changes (N = 20,000)')
    ax.grid(alpha=.25); fig.tight_layout(); fig.savefig(FIG/'report_theta_accuracy.png',dpi=180); plt.close(fig)

    fig,ax=plt.subplots(figsize=(9,2.5)); ax.axis('off')
    boxes=[('Initial conditions','Plummer / disk / collision'),('Common engine API','E0–E11; step + state'),('Diagnostics','energy / momentum'),('Measurement','CLI + 13 benchmark studies'),('Artifacts','CSV → plots → report')]
    xs=[.02,.22,.43,.64,.84]
    for i,(title,sub) in enumerate(boxes):
        ax.text(xs[i],.57,title+'\n'+sub,ha='center',va='center',fontsize=8.5,
                bbox=dict(boxstyle='round,pad=.65',facecolor='#eef4fa',edgecolor='#3b6688',linewidth=1.2),transform=ax.transAxes)
        if i<len(boxes)-1: ax.annotate('',xy=(xs[i+1]-.07,.57),xytext=(xs[i]+.07,.57),xycoords=ax.transAxes,arrowprops=dict(arrowstyle='->',color='#526579',lw=1.6))
    ax.text(.5,.12,'Parallel engine implementations also power the live C++ server and side-by-side WebGL viewer.',ha='center',fontsize=8.5,color='#444',transform=ax.transAxes)
    fig.tight_layout(); fig.savefig(FIG/'report_workflow.png',dpi=180,bbox_inches='tight'); plt.close(fig)

make_chart_files()

doc=Document(); sec=doc.sections[0]
sec.top_margin=Inches(.72); sec.bottom_margin=Inches(.72); sec.left_margin=Inches(.82); sec.right_margin=Inches(.82)
styles=doc.styles
styles['Normal'].font.name='Times New Roman'; styles['Normal']._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman')
styles['Normal'].font.size=Pt(11); styles['Normal'].paragraph_format.space_after=Pt(6); styles['Normal'].paragraph_format.line_spacing=1.12
for name,size,color in [('Heading 1',16,'17365D'),('Heading 2',13,'24476B'),('Heading 3',11,'24476B')]:
    st=styles[name]; st.font.name='Times New Roman'; st._element.rPr.rFonts.set(qn('w:eastAsia'),'Times New Roman'); st.font.size=Pt(size); st.font.bold=True; st.font.color.rgb=RGBColor.from_string(color); st.paragraph_format.space_before=Pt(10); st.paragraph_format.space_after=Pt(5)

def para(text='',bold=False,align=None,size=None,italic=False):
    p=doc.add_paragraph(); p.alignment=align
    r=p.add_run(text); r.bold=bold; r.italic=italic
    if size: r.font.size=Pt(size)
    return p
def heading(text,level=1): doc.add_heading(text,level=level)
def table(headers,rows,widths=None):
    t=doc.add_table(rows=1, cols=len(headers)); t.style='Table Grid'; t.alignment=WD_TABLE_ALIGNMENT.CENTER
    for i,h in enumerate(headers):
        c=t.rows[0].cells[i]; c.text=str(h); set_cell_shading(c,'17365D'); set_cell_margins(c)
        for r in c.paragraphs[0].runs: r.bold=True; r.font.color.rgb=RGBColor(255,255,255); r.font.size=Pt(9)
    for ri,row in enumerate(rows):
        cells=t.add_row().cells
        for i,val in enumerate(row):
            cells[i].text=str(val); cells[i].vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER; set_cell_margins(cells[i])
            for p in cells[i].paragraphs:
                p.paragraph_format.space_after=Pt(1)
                for r in p.runs:r.font.size=Pt(8.7)
            if ri%2==1:set_cell_shading(cells[i],'EFF4F8')
    doc.add_paragraph().paragraph_format.space_after=Pt(1)
    return t
def figure(path,caption,width=6.35):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.add_run().add_picture(str(path),width=Inches(width))
    c=doc.add_paragraph(); c.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=c.add_run(caption); r.bold=True; r.font.size=Pt(9.5)
    return p
def page(): doc.add_page_break()

# Cover page — retains sample institution and submitted-by details.
para('R V COLLEGE OF ENGINEERING',True,WD_ALIGN_PARAGRAPH.CENTER,20)
para('BENGALURU – 560059',True,WD_ALIGN_PARAGRAPH.CENTER,14)
para('(Autonomous Institution Affiliated to VTU, Belagavi)',False,WD_ALIGN_PARAGRAPH.CENTER,10)
para('DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING',True,WD_ALIGN_PARAGRAPH.CENTER,13)
para('COMPUTER GRAPHICS AND VIRTUAL REALITY LAB (18CS72)',True,WD_ALIGN_PARAGRAPH.CENTER,11)
for _ in range(2):doc.add_paragraph()
para('NBodyForge',True,WD_ALIGN_PARAGRAPH.CENTER,25)
para('Parallel N-Body Gravity Simulation on a Multi-Core Laptop',True,WD_ALIGN_PARAGRAPH.CENTER,15)
para('OPEN ENDED EXPERIMENT REPORT',True,WD_ALIGN_PARAGRAPH.CENTER,13)
para('VII SEMESTER  |  2026–2027',True,WD_ALIGN_PARAGRAPH.CENTER,11)
for _ in range(2):doc.add_paragraph()
para('Submitted by',True,WD_ALIGN_PARAGRAPH.CENTER,11)
para('P KOTI DARSHAN                                      1RV23CS162',True,WD_ALIGN_PARAGRAPH.CENTER,11)
para('NISCHAL RE                                            1RV23CS156',True,WD_ALIGN_PARAGRAPH.CENTER,11)
para('Under the Guidance of',True,WD_ALIGN_PARAGRAPH.CENTER,11)
para('Dr. [Guide Name], [Designation]',False,WD_ALIGN_PARAGRAPH.CENTER,11)
para('Department of Computer Science and Engineering',False,WD_ALIGN_PARAGRAPH.CENTER,10)
page()

para('R V College of Engineering, Bengaluru – 560059',True,WD_ALIGN_PARAGRAPH.CENTER,14)
para('Department of Computer Science and Engineering',True,WD_ALIGN_PARAGRAPH.CENTER,12)
heading('CERTIFICATE',1)
para('Certified that the open-ended experiment titled “NBodyForge: Parallel N-Body Gravity Simulation on a Multi-Core Laptop” has been carried out by P Koti Darshan (1RV23CS162) and Nischal Re (1RV23CS156), bona fide students of the Seventh Semester B.E., Computer Science and Engineering, R. V. College of Engineering, Bengaluru, and is submitted in partial fulfilment of the requirements for the Computer Graphics and Virtual Reality Laboratory (18CS72) during the academic year 2026–2027.')
para('The work presents a software simulator for softened gravitational interactions, a suite of parallel computation engines, a benchmark and validation pipeline, and a browser-based visual demonstration. The report describes the implementation and the recorded experimental results.')
for _ in range(3):doc.add_paragraph()
table(['Guide','Head of Department','Principal'],[['Dr. [Guide Name]\n[Designation]','Dr. Shanta Rangaswamy\nProfessor and Head','Dr. Subramanya K N\nPrincipal']])
page()

heading('DECLARATION',1)
para('We, P Koti Darshan (1RV23CS162) and Nischal Re (1RV23CS156), students of the Seventh Semester B.E., Computer Science and Engineering, R. V. College of Engineering, Bengaluru, declare that the mini-project titled “NBodyForge: Parallel N-Body Gravity Simulation on a Multi-Core Laptop” is submitted as part of the open-ended experiment for the Computer Graphics and Virtual Reality Laboratory (18CS72).')
para('The implementation and results described here are based on the project source code and the available benchmark records. Performance figures are reported from the supplied CSV files and are specific to the recorded test environment; they are not presented as universal hardware results. References to established algorithms and models are acknowledged in the bibliography.')
para('Place: Bengaluru\nDate: ____________________')
para('1. P Koti Darshan (1RV23CS162)\n\nSignature: ____________________\n\n2. Nischal Re (1RV23CS156)\n\nSignature: ____________________')
page()

heading('Acknowledgement',1)
para('Any scholastic achievement depends on guidance, encouragement and cooperation in addition to individual effort. We express our sincere gratitude to the faculty members and all those who supported the completion of this project and the preparation of this report.')
para('We are indebted to our guide, Dr. [Guide Name], [Designation], Department of Computer Science and Engineering, RVCE, Bengaluru, for support, suggestions and advice throughout the project work.')
para('We thank Dr. Ramakanth Kumar P., Professor and Dean CSE Cluster, Department of Computer Science and Engineering, RVCE, for his encouragement. We also thank Dr. Shanta Rangaswamy, Professor and Head of the Department, and Dr. Subramanya K N, Principal, RVCE, for their support.')
para('We thank the faculty members of the Department of Computer Science and Engineering, our parents, peers and friends for their assistance and encouragement.')
page()

heading('Abstract',1)
para('NBodyForge is a software project for studying the performance and correctness of gravitational N-body simulation on a multi-core computer. In the direct formulation, every particle contributes to the acceleration of every other particle. The resulting pairwise computation grows quadratically with particle count, making it a useful setting for examining data layout, CPU vector instructions, shared-memory threading, message passing and algorithmic approximation.')
para('The implementation uses softened Newtonian gravity and kick-drift-kick leapfrog integration. Twelve command-line engines (E0–E11) form a progression from an Array-of-Structures serial reference through Structure-of-Arrays, OpenMP scheduling, AVX2/FMA SIMD, cache tiling, MPI and hybrid MPI/OpenMP, to serial and threaded Barnes–Hut octrees. A C++ server streams particle data to a WebGL viewer, while Python scripts collect benchmark records, produce plots and generate report content.')
para('The recorded quick-ladder CSV at N = 13,000 reports 660.0 ms per step for E0, 32.0 ms for E6 and 20.4 ms for E7, corresponding to approximately 20.6× and 32.3× speedups over the baseline. A separate scaling CSV shows that added threads do not guarantee proportional gains on the hybrid-core machine. The Barnes–Hut measurements show a crossover over direct SIMD between 10,000 and 20,000 particles for the recorded configuration; at 100,000 particles E11 takes approximately 710 ms per step versus 2,520 ms for E5. Validation records include 66 passing checks in each of float and double builds, plus MPI and web smoke-test suites. These figures describe the supplied measurements and should be reproduced on the target computer before formal submission.')
para('Keywords: N-body simulation, high-performance computing, OpenMP, AVX2, MPI, Barnes–Hut, WebGL.',italic=True)
page()

heading('TABLE OF CONTENTS',1)
contents=[('Chapter 1: Introduction',['1.1 Background and motivation','1.2 Problem statement','1.3 Objectives','1.4 Methodology','1.5 Scope']),('Chapter 2: Requirement Specifications',['2.1 Hardware requirements','2.2 Software requirements','2.3 Functional and non-functional requirements']),('Chapter 3: System Design and Implementation',['3.1 Theory and numerical model','3.2 Architecture and data flow','3.3 Engine structure','3.4 Module description','3.5 Benchmark and validation workflow']),('Chapter 4: Results and Snapshots',['4.1 Benchmark protocol','4.2 Engine ladder','4.3 Strong scaling','4.4 Barnes–Hut crossover and accuracy','4.5 Web interface']),('Chapter 5: Evaluation, Limitations and Conclusion',['5.1 Evaluation','5.2 Limitations','5.3 Conclusion','5.4 Future enhancements']),('Chapter 6: Bibliography',['Appendix A: Source code index'])]
for ch,subs in contents:
    para(ch,True)
    for s in subs: para('    '+s)
heading('LIST OF TABLES AND FIGURES',1)
for x in ['Table 2.1: Hardware and software requirements','Table 3.1: NBodyForge engine catalogue','Table 4.1: Recorded quick-ladder results at N = 13,000','Table 4.2: Strong-scaling sample points','Table 4.3: Barnes–Hut crossover sample points','Table 4.4: Validation summary','Fig. 3.1: Project execution and measurement workflow','Fig. 4.1: Engine timings for the quick-ladder benchmark','Fig. 4.2: Strong-scaling curves from the recorded CSV','Fig. 4.3: Direct-summation and Barnes–Hut measured timings','Fig. 4.4: Barnes–Hut force error against opening angle','Fig. 4.5: NBodyForge WebGL demonstration interface']:para(x)
page()

heading('Chapter 1: Introduction',1)
para('This chapter introduces the scientific computation represented by NBodyForge and explains why it is suitable for a computer graphics and parallel-computing project. It then states the project goals, development method and boundaries of the implemented prototype.')
heading('1.1 Background and motivation',2)
para('An N-body model represents a system as particles with positions, velocities and masses. Each particle experiences the gravitational attraction of the others, so repeated force evaluation produces an evolving system such as a star cluster, disk or colliding pair of galaxies. The same mathematical structure appears in molecular dynamics, plasma modelling and particle-based visual effects, although the physical laws and force kernels may differ.')
para('A direct solver evaluates every target-source pair. For N particles, this requires approximately N² interactions per force evaluation. The regular structure of this loop makes the problem attractive for parallel hardware, but also exposes practical performance issues: memory layout, instruction-level parallelism, cache reuse, thread scheduling and communication overhead. NBodyForge makes those choices explicit as separate engines so their effects can be compared under one interface and shared validation framework.')
heading('1.2 Problem statement',2)
para('The project addresses the following problem: how can a gravitational N-body simulator preserve a consistent physical model while offering multiple implementations with different performance strategies, and how can those implementations be compared and validated using repeatable software tools? A second objective is to present the computation visually so that engine selection and particle evolution can be explored through a browser.')
heading('1.3 Objectives of the Project',2)
para('The objectives define both the computational outcome and the evidence required to evaluate it. They guide the implementation from a trusted reference calculation through optimisations and measurement to a usable visual demonstration.')
for x in ['Implement a softened-gravity model and a stable leapfrog time integrator for reproducible particle simulations.','Build a serial reference and a progression of optimized engines using SoA data, OpenMP, AVX2/FMA, cache tiling, MPI, hybrid execution and Barnes–Hut approximation.','Compare the engines using measured run times, throughput, scaling behaviour and accuracy checks, retaining raw results as CSV records.','Validate conservation, deterministic initial conditions, engine agreement, tree-force error, edge cases, and MPI and web-server behaviour.','Provide an interactive WebGL viewer that compares the E0 baseline with a selectable engine using a common simulation setup.','Document the architecture, theory, workflow, measured results and limitations so that the work can be reproduced and understood.']:
    p=doc.add_paragraph(style='List Number'); p.add_run(x)
heading('1.4 Methodology',2)
para('The development follows an incremental experimental method. A deterministic initial-condition generator and a reference engine establish a common input and comparison point. Each optimization is implemented as a separate engine that conforms to a shared interface, allowing the command-line driver, benchmark harness and web server to invoke engines consistently. Correctness checks are run before interpreting performance results.')
para('Benchmark scripts invoke the compiled simulator with controlled particle counts, thread/rank configurations, seeds and engine options. Each run produces structured CSV data; plotting and report-generation tools consume these records. This pipeline separates measurement from interpretation and preserves configuration metadata such as engine, precision, timestamp and source revision. The live viewer is used as a demonstration and is not treated as an isolated benchmark because two simulation panels compete for the same CPU resources.')
heading('1.5 Scope',2)
para('The project focuses on CPU-based simulation and the comparison of direct and tree-based force evaluation. The command-line implementation provides twelve engines, while the browser dropdown presents a smaller set selected for demonstration. Initial conditions include Plummer clusters, disk systems, collisions, uniform distributions and a solar-system sanity case. The included Python stretch work covers Numba and a CUDA-style simulator; a production GPU backend, multi-node network study and full-scale scientific validation are outside the implemented scope.')
page()

heading('Chapter 2: Requirement Specifications',1)
para('The requirements describe the environment needed to compile and run the simulator, and the behaviours expected from the software. Because NBodyForge combines native HPC code with a browser presentation layer, its requirements include compiler and parallel-runtime support as well as a modern WebGL-capable browser.')
heading('2.1 Hardware Requirements',2)
para('The project is designed for an x86-64 CPU environment. AVX2 engines require a processor and compiler that support AVX2; OpenMP uses shared-memory CPU threads, and MPI engines require an MPI runtime even when multiple processes are launched on one computer. The recorded presentation describes a hybrid laptop with four performance cores and eight efficiency cores. Results are therefore hardware-specific and should be accompanied by the machine and power-mode information when rerun.')
table(['Component','Requirement / role'],[['Processor','x86-64 CPU; AVX2-capable processor for E5–E9 optimized kernels'],['Memory','Sufficient RAM for particle state, benchmark repetitions and browser viewer'],['Parallel hardware','Multiple CPU cores for OpenMP; local MPI runtime for E7–E9'],['Display','WebGL-capable desktop browser for the live viewer'],['Storage','Space for source, CMake build outputs, CSV results and generated figures']])
heading('2.2 Software Requirements',2)
table(['Software','Use'],[['C++17 compiler and CMake','Build the simulator, server, tests and microbenchmarks'],['OpenMP','Shared-memory parallel loops and parallel tree work'],['MPI implementation','Build and execute distributed-memory variants E7–E9'],['Python 3 with NumPy/Matplotlib','Benchmark orchestration, analysis and plots'],['Web browser with WebGL','Render the interactive particle viewer'],['Make / shell environment','Convenience targets for build, tests, benchmarks and docs']])
heading('2.3 Functional and Non-functional Requirements',2)
para('Functionally, the system must create deterministic initial conditions, advance particle states using the documented integrator, expose selectable engines through the command line, calculate diagnostics, and stream simulation frames to the web viewer. The measurement workflow must store its settings with the result rows so that comparisons remain interpretable.')
para('The principal non-functional requirements are numerical stability, repeatability, clear separation between reference and optimized implementations, portability across supported x86-64 Linux environments, and transparency about approximation and measurement limits. Performance must not be reported without its particle count, configuration and measurement source.')
page()

heading('Chapter 3: System Design and Implementation',1)
para('The system design separates particle state, integration, force engines, diagnostics, measurement and presentation. This separation lets the same input and simulation protocol drive a serial reference, a threaded kernel, an MPI implementation or an approximate tree solver. It also gives the project a natural path from source code to measured evidence.')
heading('3.1 Theory and Numerical Model',2)
para('For target particle i and source particle j, the acceleration is computed using softened Newtonian gravity:')
para('aᵢ = G Σⱼ mⱼ (rⱼ − rᵢ) / (|rⱼ − rᵢ|² + ε²)³ᐟ²',True,WD_ALIGN_PARAGRAPH.CENTER,13)
para('The implementation uses normalized N-body units with G = 1 and a positive softening length ε. Softening prevents a close encounter from producing an unbounded acceleration and avoids a singular self-interaction. The pairwise kernel accumulates contributions for each target. With direct summation, the number of interactions per step scales approximately as N²; the benchmark convention counts 20 floating-point operations per interaction for comparable throughput estimates.')
para('Time integration uses kick-drift-kick leapfrog. Velocity receives a half-step acceleration update, position advances by one full step, acceleration is recomputed at the new positions, and velocity receives the second half-step. This symplectic method is chosen because its energy error is generally bounded over long integrations rather than exhibiting the systematic growth associated with a basic explicit Euler update. Diagnostics measure energy and momentum drift alongside engine agreement.')
para('Initial-condition routines support a Plummer sphere for benchmark runs, disk and collision scenarios for visual demonstrations, a uniform cold-collapse case and a solar-system sanity case. A project-owned seeded random generator makes equal-seed inputs repeatable.')
heading('3.2 Architecture and Data Flow',2)
para('The command-line driver constructs initial conditions and parameters, selects an engine through a factory, advances the simulation, gathers diagnostics and emits records. Shared types and a common engine contract keep stepping and state access consistent. The benchmark layer calls this executable and writes CSV results. Plot and report generators then derive charts and tables from those files. In a separate path, the C++ server runs the baseline and selected engine and sends particle frames to the browser, where WebGL renders each panel.')
figure(FIG/'report_workflow.png','Fig. 3.1: NBodyForge execution and evidence workflow. The benchmark artifacts flow from measured simulator runs into CSV records, plots and report material; the browser viewer is a separate presentation path.',6.45)
heading('3.3 Engine Structure',2)
para('The E0 reference is intentionally simple and uses an Array-of-Structures representation. The optimized engines use a Structure-of-Arrays layout so the coordinates and masses needed by the force loop are contiguous. Engine variants then apply one or more parallel techniques while retaining the same underlying force law for exact engines. Barnes–Hut engines replace sufficiently distant groups of particles with a mass at a cell centre of mass, trading controlled approximation for lower interaction counts.')
engine_rows=[
('E0','serial_naive','AoS serial baseline; scalar square root and division'),('E1','serial_opt','SoA serial kernel with reciprocal-square-root refinement'),('E2','omp_static','OpenMP static partitioning'),('E3','omp_sched','OpenMP runtime scheduling and chunk controls'),('E4','omp_simd_auto','Compiler-directed SIMD through OpenMP SIMD'),('E5','omp_simd_avx2','OpenMP plus AVX2/FMA, eight float targets per vector'),('E6','omp_tiled','E5 kernel with cache-oriented target/source tiling'),('E7','mpi_allgather','MPI partitioning with blocking all-gather exchange'),('E8','mpi_ring_overlap','MPI ring exchange with communication/computation overlap'),('E9','hybrid_mpi_omp','MPI ranks combined with OpenMP threads'),('E10','barnes_hut_serial','Serial octree construction and traversal'),('E11','barnes_hut_omp','Parallel octree build/walk with OpenMP')]
table(['ID','Engine','Implementation strategy'],engine_rows)
heading('3.4 Module Description',2)
para('Core modules define particle state, parameters, seeded initial conditions, timers and diagnostics. Engine modules implement force evaluation and integration behind the common engine interface, while the factory maps command-line identifiers to concrete implementations. The octree module stores spatial cells and supports Barnes–Hut traversal with an opening-angle parameter θ. MPI utilities provide block partitioning and communication helpers.')
para('The server module provides an HTTP and WebSocket endpoint and streams binary particle frames. The browser side consists of a viewer page, stylesheet and JavaScript renderer. Scripts automate tests, benchmark matrices, plot generation and report generation. CSV outputs are retained under results/, while explanatory and design documents are kept under docs/.')
heading('3.5 Benchmark and Validation Workflow',2)
para('The test workflow checks numerical agreement against E0, conservation behaviour, deterministic replay, initial-condition sanity, edge cases, tree approximation error, MPI operation and the web protocol. The benchmark workflow records run configuration and timing statistics; analysis scripts derive speedups and plots. A plotted result is only meaningful when the configuration and data source are stated, particularly when measurements come from different CSV experiments or thread counts.')
para('This organization makes the project more than an animation. It treats correctness, performance and presentation as connected parts of one reproducible computational study: the visual demonstration helps explain the simulation, while benchmark and test outputs provide evidence about execution and numerical behaviour.')
page()

heading('Chapter 4: Results and Snapshots',1)
para('This chapter summarizes the measurements present in the project results directory and selected user-interface material from the presentation. Values below are read from the recorded CSV files. They are tied to those runs and their hardware configuration; live browser speedup is discussed separately because concurrent panels distort the ratio.')
heading('4.1 Benchmark Protocol',2)
para('The quick-ladder experiment records twelve engines at N = 13,000 with a Plummer initial condition and two timed steps. The table reports the recorded median total for those two steps converted to milliseconds per step. GFLOP/s follows the project convention of 20 operations per direct interaction; Barnes–Hut uses the interactions it actually performs. Speedup is calculated here from the E0 time recorded in the same ladder. Other CSVs contain separate configurations and should not be mixed with this run.')
ladder_rows=[]
base=float(by_engine['E0']['seconds_median'])
for r in ladder:
    sec=float(r['seconds_median']); sp=base/sec
    ladder_rows.append((r['engine'],r['threads'],r['ranks'],f'{sec*500:.1f}',f'{float(r["gflops"]):.1f}',f'{sp:.1f}×'))
table(['Engine','Threads','MPI ranks','ms/step','GFLOP/s','vs E0'],ladder_rows)
para('Table 4.1: Recorded quick-ladder timings and derived speedups at N = 13,000. The speedup column is calculated from the median time in quick_ladder.csv; it describes this short two-step run. MPI entries use local ranks on the recorded machine and do not represent network scaling.',italic=True)
heading('4.2 Engine Ladder',2)
para('The E0 reference records 1.320 seconds for two steps, or 660.0 ms per step. E6 reduces this to 64.1 ms per step, a 10.3× ratio in this CSV. The presentation reports an E6 time near 32 ms, which corresponds to a different run configuration; the table and chart in this report consistently use quick_ladder.csv. E7 is the fastest recorded row in the same file at 40.8 ms per step, approximately 32.3× faster than E0. E5 achieves 75.8 ms per step, while E11 records 102.8 ms per step at this particle count. Since E11 performs an approximate and different number of force interactions, its GFLOP/s should not be interpreted as directly equivalent to direct-kernel work.')
figure(FIG/'report_engine_ladder.png','Fig. 4.1: Median time per step in the N = 13,000 quick-ladder CSV. E7 is the fastest recorded configuration in this table; E6 is the fastest single-process brute-force engine among the listed optimized CPU variants.',6.4)
heading('4.3 Strong Scaling',2)
para('Strong scaling holds a problem size fixed while increasing the number of workers. The recorded CSV does this independently for E2 at N = 8,000, E5 at N = 20,000 and E11 at N = 100,000. Since the three engine series use different particle counts, the chart compares each series with itself across thread counts; it does not rank different algorithms by absolute time.')
sc_rows=[]
for e in ('E2','E5','E11'):
    rs=[r for r in scaling if r['engine']==e]
    picks=rs if e!='E11' else [r for r in rs if int(r['threads']) in (1,4,8,16)]
    for r in picks: sc_rows.append((e,r['N'],r['threads'],f'{float(r["seconds_median"])*500:.1f}',f'{float(r["efficiency"]):.2f}'))
table(['Engine','N','Threads','ms/step','Recorded efficiency'],sc_rows)
figure(FIG/'report_strong_scaling.png','Fig. 4.2: Strong-scaling records for the fixed-size series in strong_scaling.csv. E2 and E5 are measured at different N than E11; each line should be interpreted only within its own series.',6.1)
para('For E2, increasing from one to twelve threads reduces the per-step time from about 148.4 ms to 57.4 ms, but sixteen threads is slower than twelve in this run. E5 reaches its minimum recorded time at four threads (about 73.1 ms); its 16-thread run is approximately 104.0 ms. The E11 series at N = 100,000 declines from about 1,866 ms at one thread to 340.7 ms at sixteen threads. The CSV shows non-linear scaling, illustrating the effects of hybrid-core placement, synchronization and thread overhead. The data support reporting the observed pattern; they do not alone prove a particular processor-scheduling cause.')
heading('4.4 Barnes–Hut Crossover and Accuracy',2)
para('Barnes–Hut constructs a three-dimensional octree. For a target particle, a cell may be treated as one aggregate source when its apparent size s divided by its distance d is below θ. A small θ opens more cells and improves agreement with direct summation at a higher computational cost. A larger θ accepts more aggregate cells, reducing work but increasing approximation error.')
bhrows=[]
for n in (10000,20000,50000,100000,200000):
    items={r['engine']:r for r in crossover if int(r['N'])==n}
    for e in ('E5','E11'):
        if e in items: bhrows.append((e,f'{n:,}',items[e]['threads'],f'{float(items[e]["seconds_median"])*500:.1f}'))
table(['Engine','N','Threads','ms/step'],bhrows)
para('Table 4.3: Selected brute-force E5 and threaded Barnes–Hut E11 records at θ = 0.5. Both series use 16 threads in this crossover CSV. At N = 10,000 E11 is slower; at N = 20,000 it is faster in the recorded run, so the observed crossover lies between these sampled sizes. At N = 100,000, E11 is about 3.5 times faster than E5. No E5 record exists at N = 200,000 in this file.',italic=True)
figure(FIG/'report_barnes_hut.png','Fig. 4.3: Measured median step times for E5 direct SIMD and E11 Barnes–Hut. Both axes are logarithmic. The crossover is bracketed by the 10,000 and 20,000 particle samples.',6.1)
figure(FIG/'report_theta_accuracy.png','Fig. 4.4: Recorded E11 RMS force error as a function of θ at N = 20,000. The trend shows the expected increase in error as the opening criterion accepts larger cells.',6.1)
para('The theta sweep records approximately 0.239% RMS force error at θ = 0.5 and 1.625% at θ = 1.0. Lower θ values in the same file produce smaller errors, while larger values reduce the amount of tree traversal. Individual timings are noisy and not strictly monotonic; interpretation therefore focuses on the accuracy trend and the separately sampled crossover rather than claiming that every successive θ produces a guaranteed speedup.')
heading('4.5 Web Interface',2)
para('The web demonstration presents a control area above two side-by-side particle views. The controls select particle count, engine, thread count, timestep and opening angle, and provide initial-condition presets. The left panel runs the E0 baseline and the right panel runs the chosen engine. Pause, reset, scaling-race, trail, tree-overlay and speed-colouring controls support visual inspection.')
ui=FIG/'report_web_ui.png'
if ui.exists(): figure(ui,'Fig. 4.5: NBodyForge WebGL comparison interface captured from the project presentation. The 39.5× figure shown on screen is a live ratio while both panels share the CPU; the standalone benchmark result is the appropriate value for performance comparison.',6.45)
para('The screenshot is included as a user-interface result rather than a performance chart. The presentation explains that the baseline panel runs concurrently with the chosen engine and browser, making its displayed time much larger than an isolated E0 run. This resource contention inflates the visible ratio. Accordingly, this report uses the isolated quick-ladder CSV for its formal engine speedups and treats the browser as an interactive demonstration.')
heading('4.6 Validation Results',2)
para('Validation is designed to test that performance variants preserve the intended model and that the approximate method stays within defined force-error limits. The repository test record reports 66 passing checks in the float build and 66 in the double build. It also records MPI checks over one, two and four ranks and a web-server smoke test covering HTTP delivery, WebSocket framing, frames from both panels and tree-overlay data.')
table(['Validation area','Recorded outcome'],[['Float build','66 checks; 0 failures'],['Double build','66 checks; 0 failures'],['MPI','16 checks each with 1, 2 and 4 ranks; all pass'],['Web viewer protocol','HTTP, WebSocket handshake, frames, statistics and octree stream pass'],['Exact engine agreement','Optimized brute-force engines remain within stated comparison tolerances'],['Barnes–Hut force check','RMS error checked at θ = 0.3, 0.5, 0.7 and 1.0; θ → 0 compared with direct force'],['Conservation and edge cases','Energy, momentum, deterministic seeds, small-N and invalid softening checks pass']])
para('Table 4.4: Summary of the saved test output in results/tests.txt. The detailed test log contains the individual measured errors and tolerances. These software checks establish behaviour for the recorded test cases; they do not replace independent physical validation or broad testing across compilers and processors.',italic=True)
page()

heading('Chapter 5: Evaluation, Limitations and Conclusion',1)
para('This chapter evaluates the project against its objectives, describes constraints that affect interpretation, and summarizes the outcomes. It also identifies concrete extensions that could improve the breadth of the experiment and its scientific usefulness.')
heading('5.1 Evaluation',2)
para('NBodyForge meets its central implementation objective by providing a common simulation model with a wide set of interchangeable compute strategies. The engine ladder separates algorithmic and hardware optimizations into identifiable variants, while the validation suite checks exact-engine agreement and expected approximation behaviour. The benchmark artifacts include measured runs for an engine ladder, selected strong-scaling cases and Barnes–Hut crossover and theta studies.')
para('The N = 13,000 quick ladder shows that implementation choices have large practical effects on the recorded machine: E7 is approximately 32.3× faster than E0 in the supplied CSV, while cache-tiled E6 is approximately 10.3× faster in that same file. Other timings shown in the presentation come from a different run configuration and are not mixed into this table. The tree solver is valuable at larger N, with its sampled advantage emerging between 10,000 and 20,000 particles for the recorded crossover experiment.')
para('The visual viewer provides an accessible way to observe the particle systems and compare engines, while the test suite and CSV-to-plot workflow make the project more inspectable than a standalone animation. The strongest result is therefore the integrated demonstration of numerical modelling, optimization techniques, validation and measurement. The speedup values are evidence for one environment and should be remeasured before they are generalized.')
heading('5.2 Limitations',2)
para('The measurements are tied to one laptop and to particular thread counts, compiler options, operating-system placement and short benchmark settings. A hybrid processor can schedule performance and efficiency cores differently, and a fixed equal-work partition may leave faster cores waiting for slower ones. MPI ranks running on a single laptop demonstrate the communication pattern but do not characterize inter-node network performance.')
para('The project’s result files do not contain a complete machine-information record for every experiment, and several of the thirteen planned benchmark studies are marked as planned in the presentation. The available CSVs should not be described as a complete execution of all planned experiments. Some timing points are noisy, especially at small particle counts where process and thread overhead can dominate.')
para('Barnes–Hut is an approximation whose accuracy depends on θ and the particle distribution; its force error and momentum behaviour differ from exact all-pairs computation. The browser demo runs concurrent panels and must not be used to claim isolated engine speedup. The project is CPU-oriented: a production GPU backend, large multi-node study and systematic compiler/platform matrix are not included. The simulator is an educational computational model and not a validated astrophysics package.')
heading('5.3 Conclusion',2)
para('NBodyForge implements a complete educational pipeline for exploring gravitational N-body computation. It combines a softened force model and leapfrog integration with twelve implementations ranging from a serial reference to SIMD, thread and process parallelism, cache tiling and Barnes–Hut approximation. The shared engine interface supports common command-line, test, benchmark and visualization paths.')
para('The supplied measurements demonstrate that vectorization, tiling and parallel execution can substantially reduce execution time, while the tree algorithm makes larger particle systems practical at a controlled accuracy cost. Test outputs establish that the recorded implementations pass their stated numerical and software checks. Together, these elements make the project a useful study of how computational theory, low-level architecture, measurement discipline and visual explanation can be integrated in one software system.')
heading('5.4 Future Enhancements',2)
para('Future work can make the performance study more complete by running the remaining benchmark experiments on the target laptop and recording the exact CPU, compiler, power mode, operating system and source revision. Repeating thread-placement and scheduling experiments would help test hypotheses about hybrid-core behaviour. A multi-node MPI run would distinguish communication algorithms from local process effects.')
para('Additional engineering work could include a production GPU force kernel, adaptive timesteps, richer performance-counter support outside restricted environments, and a fully parallel tree build. Longer simulations and broader distributions would improve the numerical evaluation of the tree approximation. The report pipeline could also be extended to insert automatically refreshed results and environment metadata after each benchmark run.')
page()

heading('Chapter 6: Bibliography',1)
para('The following works provide the mathematical and algorithmic background used in the simulator. Implementation-specific details are documented in the project repository, particularly THEORY.md, ARCHITECTURE.md and the source files.')
refs=[
'[1] S. J. Aarseth, M. Henon and R. Wielen, “Models for the dynamics of galaxies and star clusters,” Astronomy and Astrophysics, vol. 37, pp. 183–187, 1974. (Initial-condition background, as cited in the project attribution.)',
'[2] J. Barnes and P. Hut, “A hierarchical O(N log N) force-calculation algorithm,” Nature, vol. 324, pp. 446–449, 1986. doi:10.1038/324446a0.',
'[3] L. Nyland, M. Harris and J. Prins, “Fast N-Body Simulation with CUDA,” GPU Gems 3, Chapter 31, NVIDIA, 2007. (Interaction-count convention and parallel particle kernels.)',
'[4] S. Williams, A. Waterman and D. Patterson, “Roofline: An Insightful Visual Performance Model for Multicore Architectures,” Communications of the ACM, vol. 52, no. 4, pp. 65–76, 2009.',
'[5] G. M. Amdahl, “Validity of the Single Processor Approach to Achieving Large Scale Computing Capabilities,” AFIPS Conference Proceedings, vol. 30, pp. 483–485, 1967.',
'[6] J. L. Gustafson, “Reevaluating Amdahl’s Law,” Communications of the ACM, vol. 31, no. 5, pp. 532–533, 1988.',
'[7] OpenMP Architecture Review Board, OpenMP Application Programming Interface Specification, https://www.openmp.org/specifications/.',
'[8] MPI Forum, MPI: A Message-Passing Interface Standard, https://www.mpi-forum.org/docs/.',
'[9] Intel Corporation, Intel Intrinsics Guide, https://www.intel.com/content/www/us/en/docs/intrinsics-guide/.',
'[10] NBodyForge project documentation and source code: README.md, docs/THEORY.md, docs/ARCHITECTURE.md, docs/RESULTS.md, src/, scripts/ and results/.'
]
for ref in refs: para(ref)
heading('Appendix A: Source Code Index',1)
para('The source code is maintained in the NBodyForge project repository. The table below identifies the principal implementation and evidence-generation files; generated build objects are not source deliverables.')
table(['Path','Responsibility'],[['src/main.cpp','Command-line simulation, engine selection and result output'],['src/core/','Types, initial conditions, random generator, diagnostics and timing'],['src/engines/','Engine abstraction, kernels, E0–E11 implementations and factory'],['src/tree/','Barnes–Hut octree construction and traversal'],['src/mpi/','MPI partition and communication helpers'],['src/server/server.cpp','HTTP/WebSocket server and simulation streaming'],['web/','Browser viewer, WebGL rendering and page styling'],['tests/','Numerical, MPI and web smoke tests'],['scripts/bench.py','Benchmark orchestration and CSV generation'],['scripts/make_plots.py','Benchmark chart generation'],['scripts/make_docs.py','Results and report content generation'],['results/*.csv','Recorded experiment output used for this report']])
para('The appendix is an index rather than a source-code dump so the report remains readable. The complete implementation is included in the associated project directory.')

# Header/footer and page field.
for s in doc.sections:
    h=s.header.paragraphs[0]; h.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    rr=h.add_run('NBodyForge | Open-Ended Experiment Report'); rr.font.name='Times New Roman'; rr.font.size=Pt(8); rr.font.color.rgb=RGBColor(100,100,100)
    f=s.footer.paragraphs[0]; f.alignment=WD_ALIGN_PARAGRAPH.CENTER
    run=f.add_run('Page '); run.font.size=Pt(9)
    fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); f._p.append(fld)

doc.core_properties.title='NBodyForge: Parallel N-Body Gravity Simulation on a Multi-Core Laptop'
doc.core_properties.subject='Open-ended experiment report, Computer Graphics and Virtual Reality Laboratory'
doc.core_properties.author='P Koti Darshan; Nischal Re'
doc.save(OUT)
print(OUT)
