import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  FolderOpen, 
  Save, 
  BoxSelect, 
  MousePointer2, 
  Square, 
  Hexagon, 
  Trash2, 
  PenTool, 
  Database, 
  Settings, 
  ChevronLeft, 
  ChevronRight, 
  Hand,
  Tag,
  Plus,
  Sparkles,
  Settings2,
  HardDrive,
  LogOut,
  Copy
} from 'lucide-react';
import AnnotatorCanvas from './components/AnnotatorCanvas';
import BrandLogo from './components/BrandLogo';
import { notify, confirmDialog } from './components/Toaster';
import DatasetAttachModal from './components/DatasetAttachModal';
import ClassManagerModal from './components/ClassManagerModal';
import { getColorForIndex, getHotkeyForIndex, formatClassesFromNames } from './utils/colors';

const API_BASE = 'http://127.0.0.1:8000/api';
const LAST_IMAGE_KEY = 'segtool.lastImage';

const DEFAULT_FALLBACK_CLASSES = [
  { id: 0, name: 'Plastic', color: '#ef4444', hotkey: '1' },
  { id: 1, name: 'Paper', color: '#3b82f6', hotkey: '2' },
  { id: 2, name: 'Glass', color: '#10b981', hotkey: '3' },
  { id: 3, name: 'Metal', color: '#f59e0b', hotkey: '4' },
  { id: 4, name: 'Organic', color: '#8b5cf6', hotkey: '5' }
];

function getFolderBasename(pathStr) {
  if (!pathStr) return 'Dataset Folder';
  const parts = pathStr.replace(/\\/g, '/').split('/').filter(Boolean);
  return parts.length > 0 ? parts[parts.length - 1] : pathStr;
}

function App({ user, onLogout }) {
  const [images, setImages] = useState([]);
  const [annotatedImages, setAnnotatedImages] = useState([]);
  const [currentImageIndex, setCurrentImageIndex] = useState(-1);
  const [activeTool, setActiveTool] = useState('select');
  
  // Classes state (dynamic, auto-colored)
  const [classes, setClasses] = useState(DEFAULT_FALLBACK_CLASSES);
  const [selectedClass, setSelectedClass] = useState(DEFAULT_FALLBACK_CLASSES[0]);
  
  // Dataset location state
  const [datasetPath, setDatasetPath] = useState('');
  const [showDatasetModal, setShowDatasetModal] = useState(false);
  const [showClassModal, setShowClassModal] = useState(false);

  const [savedPolygons, setSavedPolygons] = useState([]);
  const [draftPolygon, setDraftPolygon] = useState(null);
  const [selectedShapeIndex, setSelectedShapeIndex] = useState(null);
  const [samSession, setSamSession] = useState(null);
  // Shapes picked with Shift+click, waiting to be grouped.
  const [markedShapes, setMarkedShapes] = useState([]);
  
  const [loading, setLoading] = useState(false);

  const modelInputRef = useRef(null);
  // Bumped on every SAM request and image change so late responses can be discarded.
  const samRequestRef = useRef(0);
  // Deleted shapes of the current image, newest last, for Ctrl+Z.
  const deletedRef = useRef([]);

  useEffect(() => {
    fetchDataset();
  }, []);

  const fetchDataset = async () => {
    try {
      const res = await axios.get(`${API_BASE}/dataset`);
      setImages(res.data.images || []);
      setAnnotatedImages(res.data.annotated || []);
      setDatasetPath(res.data.dataset_path || '');
      
      // Load classes if returned by backend (from classes.txt)
      if (res.data.classes && res.data.classes.length > 0) {
        const formatted = formatClassesFromNames(res.data.classes, classes);
        setClasses(formatted);
        setSelectedClass(prev => {
          if (!prev) return formatted[0];
          const found = formatted.find(c => c.name.toLowerCase() === prev.name.toLowerCase());
          return found || formatted[0];
        });
      }

      setCurrentImageIndex((prev) => {
        if (prev < 0 && res.data.images && res.data.images.length > 0) {
          // Reopen the image that was on screen before the refresh.
          let last = null;
          try { last = localStorage.getItem(LAST_IMAGE_KEY); } catch { /* storage unavailable */ }
          return Math.max(0, res.data.images.indexOf(last));
        }
        if (prev >= res.data.images?.length && res.data.images?.length > 0) return res.data.images.length - 1;
        return prev;
      });
    } catch (err) {
      console.error("Failed to fetch dataset:", err);
    }
  };

  const handleDatasetAttached = (data) => {
    setDatasetPath(data.dataset_path || '');
    setImages(data.images || []);
    setAnnotatedImages(data.annotated || []);
    
    if (data.classes && data.classes.length > 0) {
      const formatted = formatClassesFromNames(data.classes, classes);
      setClasses(formatted);
      setSelectedClass(formatted[0]);
    }
    
    setCurrentImageIndex(data.images && data.images.length > 0 ? 0 : -1);
    setSavedPolygons([]);
    setDraftPolygon(null);
    setSamSession(null);
    setSelectedShapeIndex(null);
    deletedRef.current = [];
    setMarkedShapes([]);
  };

  const handleClassesUpdated = (newClasses) => {
    setClasses(newClasses);
    if (newClasses.length > 0) {
      setSelectedClass(prev => {
        if (!prev) return newClasses[0];
        const exists = newClasses.find(c => c.id === prev.id || c.name.toLowerCase() === prev.name.toLowerCase());
        return exists || newClasses[0];
      });
    } else {
      setSelectedClass(null);
    }
  };

  useEffect(() => {
    const handleKeyDown = (e) => {
      // Ignore global hotkeys when user is typing in form inputs or modals
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) {
        return;
      }

      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        if (!e.repeat) undoDelete();
        return;
      }

      if (e.key.toLowerCase() === 'g' && !e.ctrlKey && !e.metaKey) {
        if (e.shiftKey) ungroupShapes();
        else groupShapes();
        return;
      }

      if (e.key === 'a' || e.key === 'A') {
        setCurrentImageIndex(prev => Math.max(0, prev - 1));
      } else if (e.key === 'd' || e.key === 'D') {
        setCurrentImageIndex(prev => Math.min(images.length - 1, prev + 1));
      } else if (e.key === 's' || e.key === 'S') {
        e.preventDefault();
        saveAnnotation();
      }
      
      // Dynamic Hotkeys (1-9, 0)
      const matchingClass = classes.find(c => c.hotkey === e.key);
      if (matchingClass) {
        setSelectedClass(matchingClass);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [classes, images.length, draftPolygon, samSession, savedPolygons, currentImageIndex, markedShapes, selectedShapeIndex]);

  useEffect(() => {
    samRequestRef.current += 1;
    deletedRef.current = [];
    setMarkedShapes([]);
    setLoading(false);
    setSavedPolygons([]);
    setDraftPolygon(null);
    setSelectedShapeIndex(null);
    setSamSession(null);
    
    if (currentImageIndex >= 0 && images[currentImageIndex]) {
        fetchLabels(images[currentImageIndex]);
    }
  }, [currentImageIndex]);

  useEffect(() => {
    const name = images[currentImageIndex];
    if (!name) return;
    try { localStorage.setItem(LAST_IMAGE_KEY, name); } catch { /* storage unavailable */ }
  }, [images, currentImageIndex]);

  const copyImageName = async () => {
    const name = images[currentImageIndex];
    if (!name) return;
    try {
      await navigator.clipboard.writeText(name);
      notify.success('Image name copied', 1500);
    } catch {
      notify.error('Could not copy the image name.');
    }
  };

  const deleteImage = async () => {
    const name = images[currentImageIndex];
    if (!name) return;
    const ok = await confirmDialog(`${name} and its labels will be moved to the "deleted" folder inside your dataset.`, {
      title: 'Delete this image?',
      confirmText: 'Delete',
      danger: true
    });
    if (!ok) return;
    try {
      await axios.delete(`${API_BASE}/images/${encodeURIComponent(name)}`);
    } catch (err) {
      notify.error(`Failed to delete image: ${err.response?.data?.detail || err.message}`);
      return;
    }
    const remaining = images.filter(img => img !== name);
    const next = Math.min(currentImageIndex, remaining.length - 1);
    // The index may not change, so reset and load the new image's labels here.
    samRequestRef.current += 1;
    deletedRef.current = [];
    setLoading(false);
    setSavedPolygons([]);
    setDraftPolygon(null);
    setSamSession(null);
    setSelectedShapeIndex(null);
    setMarkedShapes([]);
    setImages(remaining);
    setAnnotatedImages(prev => prev.filter(img => img !== name));
    setCurrentImageIndex(next);
    if (next === currentImageIndex && next >= 0) fetchLabels(remaining[next]);
    notify.success('Image deleted', 2000);
  };

  const jumpToImage = (e) => {
    e.preventDefault();
    const input = e.target.elements.imageNumber;
    const number = Number(input.value);
    if (!Number.isInteger(number) || number < 1 || number > images.length) {
      notify.warning(`Enter a number from 1 to ${images.length}.`);
      return;
    }
    setCurrentImageIndex(number - 1);
    input.value = '';
    // Give the keyboard shortcuts back.
    input.blur();
  };

  const fetchLabels = async (imageName) => {
    try {
      const res = await axios.get(`${API_BASE}/labels/${imageName}`);
      if (res.data.labels) {
          setSavedPolygons(res.data.labels);
      }
    } catch (err) {
      console.error("Failed to fetch labels:", err);
    }
  };

  const handleModelUpload = async (e) => {
    if (!e.target.files || e.target.files.length === 0) return;
    const file = e.target.files[0];
    const formData = new FormData();
    formData.append("file", file);
    
    try {
      await axios.post(`${API_BASE}/upload_model`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      const type = file.name.toLowerCase().includes('sam') ? 'sam' : 'yolo';
      await axios.post(`${API_BASE}/load_model`, {
        model_type: type,
        model_name: file.name
      });
      notify.success(`Loaded ${type.toUpperCase()} model: ${file.name}`);
    } catch (err) {
      notify.error(`Failed to upload model: ${err.response?.data?.detail || err.message}`);
    }
  };

  const runYolo = async () => {
    if (currentImageIndex < 0 || !selectedClass) return;
    setLoading(true);
    try {
      const res = await axios.post(`${API_BASE}/inference/yolo`, {
        image_name: images[currentImageIndex]
      });
      setDraftPolygon({
        points: res.data.polygon,
        classId: selectedClass.id
      });
      setSelectedShapeIndex(savedPolygons.length);
    } catch (err) {
      console.error(err);
    }
    setLoading(false);
  };

  const runSam = async (bbox, points = []) => {
    if (currentImageIndex < 0) return;
    const requestId = ++samRequestRef.current;
    setLoading(true);
    try {
      const res = await axios.post(`${API_BASE}/inference/sam`, {
        image_name: images[currentImageIndex],
        bbox: bbox,
        points: points
      });
      if (requestId !== samRequestRef.current) return;

      const polygon = res.data?.polygon;
      if (!Array.isArray(polygon) || polygon.length < 3) return;
      setSamSession(prev => (prev ? { ...prev, currentMask: polygon } : null));
    } catch (err) {
      if (requestId === samRequestRef.current) {
        notify.error(`Segmentation failed: ${err.response?.data?.detail || err.message}`);
      }
    } finally {
      if (requestId === samRequestRef.current) setLoading(false);
    }
  };

  const handleSamBox = (bbox) => {
    setSamSession({ bbox, points: [] });
    runSam(bbox, []);
  };

  const handleSamPoint = (pt) => {
    if (!samSession) return;
    const newPoints = [...samSession.points, pt];
    setSamSession({ ...samSession, points: newPoints });
    runSam(samSession.bbox, newPoints);
  };

  const handleManualDraw = (newPolygon) => {
    if (!selectedClass) return;
    setDraftPolygon({
      points: newPolygon,
      classId: selectedClass.id
    });
    setSelectedShapeIndex(savedPolygons.length);
  };

  const saveAnnotation = async () => {
    if (!selectedClass) {
      notify.warning("Please select or add a class first.");
      return;
    }
    let polygonToSave = null;
    if (samSession && samSession.currentMask) {
        polygonToSave = {
            points: samSession.currentMask,
            classId: selectedClass.id
        };
    } else if (draftPolygon) {
        polygonToSave = draftPolygon;
    }

    if (currentImageIndex < 0 || !polygonToSave) return;
    
    try {
      const updatedPolygons = [...savedPolygons, polygonToSave];
      await axios.post(`${API_BASE}/save_all`, {
        image_name: images[currentImageIndex],
        polygons: updatedPolygons
      });
      
      setSavedPolygons(updatedPolygons);
      setDraftPolygon(null);
      setSamSession(null);
      setSelectedShapeIndex(updatedPolygons.length - 1);
      notify.success('Annotation saved', 2000);
      
      const imgName = images[currentImageIndex];
      if (!annotatedImages.includes(imgName)) {
        setAnnotatedImages([...annotatedImages, imgName]);
      }
    } catch (err) {
      notify.error(`Failed to save annotation: ${err.response?.data?.detail || err.message}`);
    }
  };

  // Indices of every shape belonging to the same object as `index`.
  const groupMembers = (index) => {
    const group = savedPolygons[index]?.group;
    if (!group) return [index];
    return savedPolygons.map((p, i) => (p.group === group ? i : -1)).filter(i => i >= 0);
  };

  const toggleMarked = (index) => {
    if (index >= savedPolygons.length) {
      notify.warning('Save the shape before grouping it.');
      return;
    }
    setMarkedShapes(prev => (prev.includes(index) ? prev.filter(i => i !== index) : [...prev, index]));
  };

  const saveShapes = async (shapes, failure) => {
    try {
      await axios.post(`${API_BASE}/save_all`, { image_name: images[currentImageIndex], polygons: shapes });
      setSavedPolygons(shapes);
      setMarkedShapes([]);
      // Undo positions refer to the previous grouping.
      deletedRef.current = [];
      return true;
    } catch (err) {
      notify.error(failure);
      return false;
    }
  };

  const groupShapes = async () => {
    const picked = new Set(markedShapes);
    if (selectedShapeIndex !== null && selectedShapeIndex < savedPolygons.length) picked.add(selectedShapeIndex);
    const members = new Set([...picked].flatMap(groupMembers));
    if (members.size < 2) {
      notify.warning('Shift+click two or more shapes, then press G.');
      return;
    }
    if (new Set([...members].map(i => savedPolygons[i].classId)).size > 1) {
      notify.warning('Only shapes of the same class can be grouped.');
      return;
    }
    const group = `g${Date.now()}`;
    const shapes = savedPolygons.map((p, i) => (members.has(i) ? { ...p, group } : p));
    if (await saveShapes(shapes, 'Failed to group shapes.')) notify.success('Grouped as one object', 2000);
  };

  const ungroupShapes = async () => {
    const group = savedPolygons[selectedShapeIndex]?.group;
    if (!group) return;
    const shapes = savedPolygons.map(p => {
      if (p.group !== group) return p;
      const { group: _removed, ...rest } = p;
      return rest;
    });
    if (await saveShapes(shapes, 'Failed to ungroup shapes.')) notify.success('Ungrouped', 2000);
  };

  const handleDeleteShape = async (indexToDelete) => {
    if (currentImageIndex < 0) return;
    const isSaved = indexToDelete < savedPolygons.length;
    
    if (isSaved) {
        const members = groupMembers(indexToDelete);
        const newSavedPolygons = savedPolygons.filter((_, idx) => !members.includes(idx));
        try {
            await axios.post(`${API_BASE}/save_all`, {
                image_name: images[currentImageIndex],
                polygons: newSavedPolygons
            });
            deletedRef.current.push({ items: members.map(i => ({ shape: savedPolygons[i], index: i })), isDraft: false });
            setSavedPolygons(newSavedPolygons);
            setSelectedShapeIndex(null);
            setMarkedShapes([]);
        } catch (err) {
            notify.error("Failed to delete shape.");
        }
    } else if (draftPolygon) {
        deletedRef.current.push({ shape: draftPolygon, isDraft: true });
        setDraftPolygon(null);
    }
  };

  const undoDelete = async () => {
    const last = deletedRef.current.pop();
    if (!last) return;

    if (last.isDraft) {
      // Don't overwrite a newer unsaved shape.
      if (draftPolygon) {
        deletedRef.current.push(last);
        notify.warning('Save or delete the current unsaved shape first.');
        return;
      }
      setDraftPolygon(last.shape);
      setSelectedShapeIndex(savedPolygons.length);
      return;
    }

    const restored = [...savedPolygons];
    last.items.forEach(({ shape, index }) => restored.splice(index, 0, shape));
    const imageName = images[currentImageIndex];
    try {
      await axios.post(`${API_BASE}/save_all`, { image_name: imageName, polygons: restored });
      setSavedPolygons(restored);
      setSelectedShapeIndex(last.items[0].index);
      setMarkedShapes([]);
      setAnnotatedImages(prev => (prev.includes(imageName) ? prev : [...prev, imageName]));
    } catch (err) {
      deletedRef.current.push(last);
      notify.error('Failed to restore shape.');
    }
  };

  const updateShapeClass = async (index, newClassId) => {
    if (index === savedPolygons.length && draftPolygon) {
        setDraftPolygon({ ...draftPolygon, classId: newClassId });
    } else {
        const newSaved = [...savedPolygons];
        groupMembers(index).forEach(i => { newSaved[i].classId = newClassId; });
        try {
            await axios.post(`${API_BASE}/save_all`, {
                image_name: images[currentImageIndex],
                polygons: newSaved
            });
            setSavedPolygons(newSaved);
        } catch (err) {
            notify.error("Failed to update class.");
        }
    }
  };

  const updateShapePoints = async (index, newPoints) => {
    if (index === savedPolygons.length && draftPolygon) {
        setDraftPolygon({ ...draftPolygon, points: newPoints });
    } else {
        const newSaved = [...savedPolygons];
        newSaved[index].points = newPoints;
        try {
            await axios.post(`${API_BASE}/save_all`, {
                image_name: images[currentImageIndex],
                polygons: newSaved
            });
            setSavedPolygons(newSaved);
        } catch (err) {
            notify.error("Failed to update points.");
        }
    }
  };

  const updateShapePointsLocal = (index, newPoints) => {
    if (index === savedPolygons.length && draftPolygon) {
        setDraftPolygon({ ...draftPolygon, points: newPoints });
    } else {
        const newSaved = [...savedPolygons];
        newSaved[index].points = newPoints;
        setSavedPolygons(newSaved);
    }
  };

  const allPolygons = [...savedPolygons];
  if (draftPolygon) allPolygons.push(draftPolygon);

  // One sidebar row per object: grouped shapes share the row of their first part.
  const objectRows = allPolygons
    .map((poly, idx) => ({ poly, idx }))
    .filter(({ poly, idx }) => !poly.group || allPolygons.findIndex(p => p.group === poly.group) === idx);
  const selectedGroup = allPolygons[selectedShapeIndex]?.group;
  const highlighted = [
    ...markedShapes,
    ...(selectedGroup ? groupMembers(selectedShapeIndex) : [])
  ];

  return (
    <div className="cvat-app">
      {/* Hidden model upload input */}
      <input type="file" ref={modelInputRef} style={{display: 'none'}} accept=".pt" onChange={handleModelUpload} />

      {/* MODALS */}
      <DatasetAttachModal
        isOpen={showDatasetModal}
        onClose={() => setShowDatasetModal(false)}
        currentDatasetPath={datasetPath}
        imagesCount={images.length}
        annotatedCount={annotatedImages.length}
        classesCount={classes.length}
        onDatasetAttached={handleDatasetAttached}
      />

      <ClassManagerModal
        isOpen={showClassModal}
        onClose={() => setShowClassModal(false)}
        currentClasses={classes}
        onClassesUpdated={handleClassesUpdated}
      />

      {/* TOP HEADER */}
      <header className="cvat-header">
        <div className="header-brand">
          <BrandLogo size={24} />
          <span>Assimilate Vision</span>
        </div>

        <div className="header-nav">
          <button className="nav-btn" onClick={() => setCurrentImageIndex(prev => Math.max(0, prev - 1))} disabled={currentImageIndex <= 0}>
            <ChevronLeft size={16} />
          </button>
          <div className="nav-info">
             {images.length > 0 && currentImageIndex >= 0 ? `${images[currentImageIndex]} (${currentImageIndex + 1} / ${images.length})` : 'No images'}
          </div>
          <button className="nav-btn" onClick={() => setCurrentImageIndex(prev => Math.min(images.length - 1, prev + 1))} disabled={currentImageIndex >= images.length - 1 || images.length === 0}>
            <ChevronRight size={16} />
          </button>
          <button type="button" className="nav-btn" onClick={copyImageName} disabled={currentImageIndex < 0 || images.length === 0} title="Copy image name">
            <Copy size={14} />
          </button>
          <button type="button" className="nav-btn" onClick={deleteImage} disabled={currentImageIndex < 0 || images.length === 0} title="Delete this image">
            <Trash2 size={14} />
          </button>
          <form onSubmit={jumpToImage} noValidate>
            <input
              name="imageNumber"
              type="number"
              min="1"
              max={images.length}
              className="form-input"
              style={{ width: 90, padding: '3px 8px' }}
              placeholder="Go to #"
              title="Type an image number and press Enter"
              disabled={images.length === 0}
            />
          </form>
        </div>

        <div className="header-actions">
           {/* Dataset Main Folder Location Button (Replacing generic upload) */}
           <button 
             type="button" 
             className="dataset-location-btn" 
             onClick={() => setShowDatasetModal(true)} 
             title="Attach Dataset Main Folder Location"
           >
              <FolderOpen size={15} color="var(--accent-blue)" />
              <div className="dataset-btn-content">
                <span className="dataset-btn-label">Dataset</span>
                <span className="dataset-btn-path" title={datasetPath || 'Click to attach dataset folder'}>
                  {datasetPath ? getFolderBasename(datasetPath) : 'Attach Folder'}
                </span>
              </div>
              <span className="dataset-btn-badge" title={`${images.length} images loaded`}>
                {images.length}
              </span>
           </button>

           {/* Quick Classes Modal Trigger */}
           <button 
             type="button" 
             className="classes-manage-trigger-btn" 
             onClick={() => setShowClassModal(true)}
             title="Manage Annotation Classes & Auto Colors"
           >
              <Tag size={14} color="#10b981" />
              <span>Classes ({classes.length})</span>
           </button>

           {/* Save Annotation */}
           <button 
             type="button" 
             className="primary-btn" 
             onClick={saveAnnotation} 
             disabled={!draftPolygon && !(samSession && samSession.currentMask)}
           >
              <Save size={15} /> Save (S)
           </button>

           {user && (
             <button
               type="button"
               className="secondary-btn"
               onClick={onLogout}
               title={`Signed in as ${user.username}`}
             >
               <LogOut size={14} /> {user.username}
             </button>
           )}
        </div>
      </header>

      {/* LEFT TOOLBAR */}
      <aside className="cvat-toolbar">
         <button type="button" className={`tool-icon-btn ${activeTool === 'pan' ? 'active' : ''}`} onClick={() => setActiveTool('pan')} title="Pan (Drag canvas)">
           <Hand size={18} />
         </button>
         <button className={`tool-icon-btn ${activeTool === 'select' ? 'active' : ''}`} onClick={() => setActiveTool('select')} title="Pointer (Edit/Select)">
           <MousePointer2 size={18} />
         </button>
         <div className="toolbar-divider"></div>
         <button className={`tool-icon-btn ${activeTool === 'rect' ? 'active' : ''}`} onClick={() => setActiveTool('rect')} title="Draw Rectangle">
           <Square size={18} />
         </button>
         <button className={`tool-icon-btn ${activeTool === 'polygon' ? 'active' : ''}`} onClick={() => setActiveTool('polygon')} title="Draw Polygon">
           <Hexagon size={18} />
         </button>
         <button className={`tool-icon-btn ${activeTool === 'freehand' ? 'active' : ''}`} onClick={() => setActiveTool('freehand')} title="Draw Freehand">
           <PenTool size={18} />
         </button>
         <div className="toolbar-divider"></div>
         <button className={`tool-icon-btn ${activeTool === 'sam' ? 'active' : ''}`} onClick={() => setActiveTool('sam')} title="SAM Auto-Segment">
           <MousePointer2 size={18} color="#10b981" />
         </button>
         <button className={`tool-icon-btn ${activeTool === 'yolo' ? 'active' : ''}`} onClick={() => { setActiveTool('yolo'); runYolo(); }} title="YOLO Auto-Detect">
           <BoxSelect size={18} color="#eab308" />
         </button>
         
         <div style={{flex: 1}}></div>
         <button className="tool-icon-btn" onClick={() => modelInputRef.current.click()} title="Upload Model (.pt)">
           <Settings size={18} />
         </button>
      </aside>

      {/* CENTER CANVAS */}
      <main className="cvat-workspace">
        {images.length > 0 && currentImageIndex >= 0 ? (
          <AnnotatorCanvas 
            imageUrl={`http://127.0.0.1:8000/images/${encodeURIComponent(images[currentImageIndex])}`}
            polygons={allPolygons}
            activeTool={activeTool}
            samSession={samSession}
            onSamBox={handleSamBox}
            onSamPoint={handleSamPoint}
            onManualDraw={handleManualDraw}
            onDeleteShape={handleDeleteShape}
            highlighted={highlighted}
            onToggleMark={toggleMarked}
            classes={classes}
            selectedClassId={selectedClass ? selectedClass.id : 0}
            selectedShapeIndex={selectedShapeIndex}
            setSelectedShapeIndex={setSelectedShapeIndex}
            updateShapePoints={updateShapePoints}
            updateShapePointsLocal={updateShapePointsLocal}
          />
        ) : (
          <div className="empty-workspace-placeholder">
            <FolderOpen size={48} style={{ opacity: 0.35, marginBottom: '16px', color: 'var(--accent-blue)' }} />
            <div style={{ fontSize: '15px', fontWeight: 600, color: 'var(--text-active)', marginBottom: '6px' }}>
              No images loaded
            </div>
            <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '16px' }}>
              Attach your dataset main folder location to begin annotating.
            </div>
            <button type="button" className="primary-btn" onClick={() => setShowDatasetModal(true)}>
              <FolderOpen size={15} /> Attach Dataset Folder
            </button>
          </div>
        )}

        {loading && (
          <div style={{ position: 'absolute', top: 16, right: 16, backgroundColor: '#1e1e1e', padding: '8px 16px', borderRadius: '8px', zIndex: 1000, display: 'flex', alignItems: 'center', gap: '8px', border: '1px solid #383838', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.5)' }}>
            <div className="loading-spinner" style={{ width: 16, height: 16, marginBottom: 0, borderWidth: 2 }}></div>
            <span style={{ fontSize: '12px', fontWeight: 500 }}>Processing...</span>
          </div>
        )}
      </main>

      {/* RIGHT SIDEBAR */}
      <aside className="cvat-sidebar">
        
        {/* Classes Section */}
        <div className="sidebar-section">
          <div className="section-header">
            <span>Label Class {classes.length > 0 ? `(1-${Math.min(9, classes.length)})` : ''}</span>
            <button 
              type="button" 
              className="section-header-action-btn"
              onClick={() => setShowClassModal(true)}
              title="Add or Manage Classes & Colors"
            >
              <Plus size={13} /> Add
            </button>
          </div>
          
          <div className="section-content" style={{padding: '10px 14px', gap: '10px'}}>
            {classes.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '8px 0' }}>
                <div style={{ color: 'var(--text-muted)', fontSize: '11px', marginBottom: '8px' }}>No classes defined</div>
                <button type="button" className="secondary-btn" style={{ width: '100%', justifyContent: 'center' }} onClick={() => setShowClassModal(true)}>
                  <Plus size={13} /> Add Classes
                </button>
              </div>
            ) : (
              <>
                {/* Active Class Dropdown */}
                <div className="class-select-wrapper">
                  <div 
                    className="selected-class-color-indicator" 
                    style={{ backgroundColor: selectedClass?.color || '#fff' }}
                  ></div>
                  <select 
                    className="class-selector"
                    value={selectedClass ? selectedClass.id : ''}
                    onChange={(e) => {
                        const cls = classes.find(c => c.id === parseInt(e.target.value));
                        if (cls) setSelectedClass(cls);
                    }}
                  >
                    {classes.map(cls => (
                        <option key={cls.id} value={cls.id}>
                            {cls.hotkey ? `[${cls.hotkey}] ` : ''}{cls.name}
                        </option>
                    ))}
                  </select>
                </div>

                {/* Quick Class Chips with auto-assigned colors */}
                <div className="quick-classes-pills">
                  {classes.slice(0, 10).map(cls => (
                    <button
                      key={cls.id}
                      type="button"
                      className={`quick-class-pill ${selectedClass?.id === cls.id ? 'active' : ''}`}
                      onClick={() => setSelectedClass(cls)}
                      style={{
                        borderColor: selectedClass?.id === cls.id ? cls.color : 'var(--border-color)',
                        backgroundColor: selectedClass?.id === cls.id ? `${cls.color}25` : 'transparent'
                      }}
                      title={`Select ${cls.name} (Key: ${cls.hotkey || cls.id})`}
                    >
                      <span className="pill-dot" style={{ backgroundColor: cls.color }}></span>
                      <span className="pill-name">{cls.name}</span>
                      {cls.hotkey && <span className="pill-key">{cls.hotkey}</span>}
                    </button>
                  ))}
                  {classes.length > 10 && (
                    <button
                      type="button"
                      className="quick-class-pill more"
                      onClick={() => setShowClassModal(true)}
                    >
                      +{classes.length - 10} more
                    </button>
                  )}
                </div>
              </>
            )}
          </div>
        </div>

        {/* Objects Section */}
        <div className="sidebar-section flex-1" style={{maxHeight: '40%'}}>
          <div className="section-header">
            <span>Objects</span>
            <span className="count-badge">{objectRows.length}</span>
          </div>
          <div className="section-content">
              {allPolygons.length === 0 && <div style={{color: 'var(--text-muted)', fontSize: '11px', textAlign: 'center', padding: '12px 0'}}>No objects annotated on this image.</div>}
              {savedPolygons.length > 1 && (
                <div style={{ display: 'flex', gap: '6px' }}>
                  <button type="button" className="subtle-btn" onClick={groupShapes} title="Shift+click shapes, then press G">Group (G)</button>
                  <button type="button" className="subtle-btn" onClick={ungroupShapes} disabled={!selectedGroup} title="Shift+G">Ungroup</button>
                </div>
              )}
              {objectRows.map(({ poly, idx }) => {
                const parts = poly.group ? allPolygons.filter(p => p.group === poly.group).length : 1;
                const isSelected = selectedShapeIndex === idx || (poly.group && poly.group === selectedGroup);
                const shapeClass = classes.find(c => c.id === poly.classId);
                const shapeColor = shapeClass ? shapeClass.color : '#ffffff';
                return (
                  <div 
                      key={idx} 
                      className={`anno-item ${isSelected || markedShapes.includes(idx) ? 'selected' : ''} ${idx === savedPolygons.length ? 'draft' : ''}`} 
                      onClick={(e) => (e.shiftKey ? toggleMarked(idx) : setSelectedShapeIndex(idx))}
                  >
                      <div className="anno-color-box" style={{backgroundColor: shapeColor}}></div>
                      <select 
                          value={poly.classId}
                          onChange={(e) => updateShapeClass(idx, parseInt(e.target.value))}
                          className="anno-select-sm"
                      >
                          {classes.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                      </select>
                      {parts > 1 && <span className="count-badge" title={`${parts} parts grouped as one object`}>×{parts}</span>}
                      <button className="anno-action-btn" onClick={(e) => { e.stopPropagation(); handleDeleteShape(idx); }} title="Delete shape">
                          <Trash2 size={13} />
                      </button>
                  </div>
                );
              })}
          </div>
        </div>

        {/* Dataset Section */}
        <div className="sidebar-section flex-1">
          <div className="section-header">
            <span>Dataset Files</span>
            <span className="count-badge">{annotatedImages.length}/{images.length} Done</span>
          </div>
          <div className="section-content">
            {images.length === 0 && (
              <div style={{color: 'var(--text-muted)', fontSize: '11px', textAlign: 'center', marginTop: '20px'}}>
                <Database size={24} style={{opacity: 0.5, marginBottom: '8px'}} />
                <div>Dataset is empty</div>
                <button 
                  type="button" 
                  className="subtle-btn" 
                  style={{ marginTop: '10px', width: '100%', justifyContent: 'center' }}
                  onClick={() => setShowDatasetModal(true)}
                >
                  <FolderOpen size={13} /> Attach Folder
                </button>
              </div>
            )}
            {images.map((img, idx) => (
              <div 
                key={img} 
                className={`file-item ${currentImageIndex === idx ? 'active' : ''}`}
                onClick={() => setCurrentImageIndex(idx)}
              >
                <span style={{overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap'}} title={img}>
                  {img}
                </span>
                <div className={`status-dot ${annotatedImages.includes(img) ? 'done' : ''}`} title={annotatedImages.includes(img) ? 'Annotated' : 'Unannotated'}></div>
              </div>
            ))}
          </div>
        </div>

      </aside>

    </div>
  );
}

export default App;
