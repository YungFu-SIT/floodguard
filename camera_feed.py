from PIL import Image, ImageDraw, ImageFilter
from random import Random
from models import Frame, LOCATIONS
from functools import lru_cache
from math import sin


class FakeCameraFeed:
    """Synthetic street scenes, with independent camera clocks and moving traffic."""
    SCENARIOS = {'dry': 0, 'rain': .04, 'reflection': .12, 'possible': .39,
                 'flood': .92, 'clear': 0, 'night_rain': .04, 'severe': 1.0}
    EXPECTED = {'dry': False, 'rain': False, 'reflection': False, 'possible': True,
                'flood': True, 'clear': False, 'night_rain': False, 'severe': True}
    WEATHER = {'dry': (0,0,False), 'rain': (24,35,True), 'reflection': (8,20,False),
               'possible': (32,55,True), 'flood': (48,80,True), 'clear': (0,42,False),
               'night_rain': (20,35,True), 'severe': (65,105,True)}
    SCENES = {'bukit':('TREE-LINED ARTERIAL', 4), 'orchard':('COMMERCIAL CORRIDOR', 7),
              'bedok':('HDB ESTATE', 5), 'jurong':('BUSINESS DISTRICT', 6),
              'punggol':('WATERFRONT ESTATE', 5), 'woodlands':('REGIONAL ARTERIAL', 4),
              'yishun':('NEIGHBOURHOOD ROAD', 3), 'changi':('AIRPORT APPROACH', 2),
              'harbourfront':('COASTAL COMMERCIAL ROAD', 5)}
    FRAME_WIDTH, FRAME_HEIGHT = 640, 360
    VANISHING_X = dict(zip(LOCATIONS, (290, 360, 310, 345, 285, 350, 300, 335, 310)))

    def __init__(self):
        self.camera_frame_counts = {}

    def frame(self, scenario, location='bukit'):
        if scenario not in self.SCENARIOS or location not in LOCATIONS:
            raise ValueError('Unknown camera or scenario')
        frame_number = self.camera_frame_counts.get(location, 0) + 1
        self.camera_frame_counts[location] = frame_number
        return self.render(scenario, location, frame_number % 36)

    def random_scenarios(self, random_seed):
        random_generator = Random(random_seed)
        return {location: random_generator.choice(tuple(self.SCENARIOS)) for location in LOCATIONS}

    @staticmethod
    @lru_cache(maxsize=18)
    def background(location, wet, night):
        frame_width,frame_height=FakeCameraFeed.FRAME_WIDTH,FakeCameraFeed.FRAME_HEIGHT
        random_generator=Random(location); _, building_density=FakeCameraFeed.SCENES[location]
        background_image=Image.new('RGB',(frame_width,frame_height)); drawing=ImageDraw.Draw(background_image)
        # Layered skyline and atmospheric haze.
        for pixel_y in range(frame_height):
            haze_fraction=min(1,pixel_y/180); sky_color=(30,38,45) if night else ((128,140,147) if wet else (143,181,204))
            drawing.line((0,pixel_y,frame_width,pixel_y),fill=tuple(int(channel+haze_fraction*(18 if night else 31)) for channel in sky_color))
        for pixel_x in range(-25,frame_width, max(39,100-building_density*8)):
            building_width=random_generator.randint(34,76); top_y=random_generator.randint(24,104) if building_density>3 else random_generator.randint(76,127)
            shade=random_generator.randint(111,161); facade=(shade,shade+3,shade+2) if not night else (49,53,57)
            drawing.rectangle((pixel_x,top_y,pixel_x+building_width,187),fill=facade)
            drawing.polygon([(pixel_x+building_width,top_y),(pixel_x+building_width+13,top_y+10),(pixel_x+building_width+13,187),(pixel_x+building_width,187)],fill=tuple(max(0,color-22) for color in facade))
            for window_y in range(top_y+9,180,12):
                for window_x in range(pixel_x+5,pixel_x+building_width-5,10):
                    color=(191,164,102) if night and random_generator.random()<.25 else (69,83,89) if not night else (29,37,44)
                    drawing.rectangle((window_x,window_y,window_x+6,window_y+7),fill=color)
            drawing.line((pixel_x,top_y,pixel_x+building_width,top_y),fill=tuple(min(255,color+22) for color in facade),width=2)
        drawing.rectangle((0,163,frame_width,frame_height),fill=(55,73,49) if not night else (30,42,30))
        # Pavements, gutters and perspective carriageway.
        vanishing_x=FakeCameraFeed.VANISHING_X[location]; horizon=142
        drawing.polygon([(vanishing_x-24,horizon),(vanishing_x+24,horizon),(frame_width,frame_height),(0,frame_height)],fill=(116,118,112))
        drawing.polygon([(vanishing_x-17,horizon),(vanishing_x+17,horizon),(frame_width-15,frame_height),(15,frame_height)],fill=(68,70,70) if wet else (83,84,80))
        for road_side in (-1,1):
            drawing.line((vanishing_x+road_side*20,horizon,320+road_side*304,frame_height),fill=(191,190,173),width=3)
            for tree_index in range(5):
                pixel_y=165+tree_index*tree_index*8; center=vanishing_x+(320-vanishing_x)*(pixel_y-horizon)/218; pixel_x=int(center+road_side*(35+(pixel_y-horizon)*1.38))
                if not 0<pixel_x<frame_width: continue
                tree_radius=9+tree_index*6; trunk=(73,68,54) if not night else (37,39,32)
                drawing.line((pixel_x,pixel_y,pixel_x,pixel_y-tree_radius*2),fill=trunk,width=max(2,tree_index+2))
                for leaf_index in range(45):
                    leaf_offset_x=random_generator.randint(-tree_radius,tree_radius); leaf_offset_y=random_generator.randint(-tree_radius*2,-tree_radius//2); leaf_radius=random_generator.randint(4,max(5,tree_radius//2))
                    color=(random_generator.randint(32,72),random_generator.randint(66,112),random_generator.randint(33,65)) if not night else (25,43+random_generator.randrange(20),30)
                    drawing.ellipse((pixel_x+leaf_offset_x-leaf_radius,pixel_y+leaf_offset_y-leaf_radius,pixel_x+leaf_offset_x+leaf_radius,pixel_y+leaf_offset_y+leaf_radius),fill=color)
                if tree_index%2==0:
                    lamp_x=pixel_x-road_side*13; top_y=pixel_y-tree_radius*3
                    drawing.line((lamp_x,pixel_y,lamp_x,top_y,lamp_x-road_side*12,top_y-5),fill=(125,130,128),width=2)
                    drawing.ellipse((lamp_x-road_side*12-4,top_y-8,lamp_x-road_side*12+4,top_y-3),fill=(230,204,130) if night else (184,188,184))
        for pixel_y in [151,164,183,211,249,303]:
            perspective_scale=(pixel_y-horizon)/218
            pixel_x=int(vanishing_x+(320-vanishing_x)*perspective_scale); drawing.line((pixel_x,pixel_y,pixel_x+int((320-vanishing_x)*perspective_scale*.08),pixel_y+max(3,int(perspective_scale*24))),fill=(200,199,181),width=max(1,int(perspective_scale*5)))
        for _ in range(11000):
            pixel_y=random_generator.randrange(150,frame_height); road_half_width=int((pixel_y-horizon)*1.37); pixel_x=int(vanishing_x+(320-vanishing_x)*(pixel_y-horizon)/218)+random_generator.randrange(-road_half_width,road_half_width+1)
            if 15<pixel_x<frame_width-15:
                asphalt_shade=random_generator.randint(55,94); drawing.point((pixel_x,pixel_y),fill=(asphalt_shade,asphalt_shade,asphalt_shade-1))
        # Roadside sign and traffic lights; location-specific, not actual street footage.
        drawing.rectangle((38,116,134,145),fill=(30,82,72),outline=(171,189,171),width=2)
        drawing.text((43,121),LOCATIONS[location].name[:16],fill=(230,235,222))
        drawing.line((49,145,49,208),fill=(109,112,106),width=4)
        drawing.line((486,192,486,96,455,96),fill=(79,83,82),width=5)
        drawing.rounded_rectangle((450,95,462,125),radius=2,fill=(33,38,36))
        for pixel_y,color in [(101,(95,28,23)),(110,(95,77,27)),(119,(65,177,84))]: drawing.ellipse((453,pixel_y-3,459,pixel_y+3),fill=color)
        return background_image

    @staticmethod
    def render(scenario, location, frame_number):
        frame_width,frame_height=FakeCameraFeed.FRAME_WIDTH,FakeCameraFeed.FRAME_HEIGHT
        night=scenario=='night_rain'; wet=scenario not in ('dry','clear'); random_generator=Random(f'{location}:{frame_number}')
        image=FakeCameraFeed.background(location,wet,night).copy(); drawing=ImageDraw.Draw(image)
        water_level=FakeCameraFeed.SCENARIOS[scenario]; water_top_y=round(frame_height-frame_height*.53*water_level); vanishing_x=FakeCameraFeed.VANISHING_X[location]
        # Reflective, irregular water surface. Actual pixels drive the demo classifier.
        if water_level:
            water_image=Image.new("RGB",(frame_width,frame_height)); water_drawing=ImageDraw.Draw(water_image); water_mask=Image.new("L",(frame_width,frame_height)); mask_drawing=ImageDraw.Draw(water_mask)
            for pixel_y in range(max(142,water_top_y-5),frame_height):
                road_half_width=max(0,int((pixel_y-142)*1.38)); center=int(vanishing_x+(320-vanishing_x)*(pixel_y-142)/218); left=max(16,center-road_half_width); right=min(frame_width-16,center+road_half_width)
                ripple=int(5*sin(pixel_y*.21+frame_number*.3)); color=(75+ripple+random_generator.randrange(7),111+ripple+random_generator.randrange(9),130+ripple+random_generator.randrange(9))
                if night: color=(32,48,56)
                water_drawing.line((left,pixel_y,right,pixel_y),fill=color)
                if pixel_y>=water_top_y+5: mask_drawing.line((left,pixel_y,right,pixel_y),fill=255)
                else:
                    for pixel_x in range(left,right+1):
                        if pixel_y>=water_top_y+4*sin(pixel_x*.043+frame_number*.15)+2*sin(pixel_x*.11): mask_drawing.point((pixel_x,pixel_y),fill=255)
                for _ in range(3):
                    pixel_x=random_generator.randint(left,max(left,right)); length=random_generator.randint(4, max(5,(right-left)//4));
                    water_drawing.line((pixel_x,pixel_y,min(right,pixel_x+length),pixel_y),fill=(113,140,151) if not night else (47,65,71))
                if pixel_y%11==0:
                    pixel_x=center+int(sin(pixel_y*.15)*7);water_drawing.line((pixel_x,pixel_y,pixel_x+3,pixel_y+2),fill=(161,169,166),width=1)
            image.paste(water_image,(0,0),water_mask); drawing=ImageDraw.Draw(image)
        # Cars at varying distance, including glazing, mirrors, tires and lamps.
        traffic=[(-1,0,(175,180,181)),(1,13,(64,72,81)),(-1,24,(145,61,51)),(1,7,(202,204,191))]
        for lane,offset,color in sorted(traffic,key=lambda traffic_vehicle:(frame_number+traffic_vehicle[1])%36):
            progress=((frame_number+offset+list(LOCATIONS).index(location)*3)%36)/36; pixel_y=int(151+progress**1.5*184); perspective_scale=(pixel_y-130)/170; pixel_x=int(vanishing_x+(320-vanishing_x)*(pixel_y-142)/218+lane*80*perspective_scale); vehicle_half_width=max(5,int(32*perspective_scale)); vehicle_half_height=max(3,int(17*perspective_scale))
            drawing.ellipse((pixel_x-vehicle_half_width-4,pixel_y+vehicle_half_height-5,pixel_x+vehicle_half_width+4,pixel_y+vehicle_half_height+5),fill=(45,52,51))
            for side in (-1,1):
                detail_x=pixel_x+side*(vehicle_half_width-2); drawing.rounded_rectangle((detail_x-3,pixel_y+vehicle_half_height-9,detail_x+3,pixel_y+vehicle_half_height+3),radius=2,fill=(29,32,32))
            drawing.rounded_rectangle((pixel_x-vehicle_half_width,pixel_y-vehicle_half_height,pixel_x+vehicle_half_width,pixel_y+vehicle_half_height),radius=max(2,int(5*perspective_scale)),fill=color,outline=(46,53,54),width=1)
            drawing.polygon([(pixel_x-vehicle_half_width+max(2,int(6*perspective_scale)),pixel_y-vehicle_half_height),(pixel_x+vehicle_half_width-max(2,int(6*perspective_scale)),pixel_y-vehicle_half_height),(pixel_x+vehicle_half_width//2,pixel_y-1),(pixel_x-vehicle_half_width//2,pixel_y-1)],fill=(44,60,65))
            drawing.line((pixel_x-vehicle_half_width+3,pixel_y+2,pixel_x+vehicle_half_width-3,pixel_y+2),fill=tuple(max(0,channel-25) for channel in color),width=1)
            for side in (-1,1):
                detail_x=pixel_x+side*int(vehicle_half_width*.72);drawing.rectangle((detail_x-3,pixel_y+vehicle_half_height-5,detail_x+3,pixel_y+vehicle_half_height-2),fill=(192,48,38) if lane<0 else (233,225,184))
            drawing.rectangle((pixel_x-4,pixel_y+vehicle_half_height-4,pixel_x+4,pixel_y+vehicle_half_height-1),fill=(192,192,180))
            if wet and pixel_y>=water_top_y:
                for reflection_index in range(4):
                    reflection_y=pixel_y+vehicle_half_height+reflection_index*2; drawing.line((pixel_x-vehicle_half_width//2+reflection_index,reflection_y,pixel_x+vehicle_half_width//2-reflection_index,reflection_y),fill=(116,146,156),width=1)
        if wet:
            overlay=Image.new('RGBA',(frame_width,frame_height)); rain=ImageDraw.Draw(overlay)
            for _ in range(450 if scenario in ('flood','severe','night_rain') else 230):
                pixel_x=random_generator.randrange(frame_width);pixel_y=random_generator.randrange(frame_height);streak_length=random_generator.randrange(5,17);rain.line((pixel_x,pixel_y,pixel_x-3,pixel_y+streak_length),fill=(205,218,221,random_generator.randrange(24,100)),width=1)
            image=Image.alpha_composite(image.convert('RGBA'),overlay).convert('RGB')
        # Mild CCTV compression-like softness and telemetry overlay.
        image=image.filter(ImageFilter.GaussianBlur(.35)); drawing=ImageDraw.Draw(image)
        drawing.rectangle((0,0,frame_width,24),fill=(26,35,39));drawing.text((9,6),f'CAM {list(LOCATIONS).index(location)+1:02}  |  {LOCATIONS[location].name.upper()}  |  SIMULATED',fill=(231,239,238));drawing.ellipse((frame_width-52,8,frame_width-44,16),fill=(225,65,57));drawing.text((frame_width-39,6),'REC',fill=(230,235,233))
        drawing.rectangle((0,frame_height-19,frame_width,frame_height),fill=(27,36,40));drawing.text((8,frame_height-15),f'{FakeCameraFeed.SCENES[location][0]}   /   FRAME {frame_number:02}',fill=(204,215,215))
        return Frame(frame_width,frame_height,tuple(image.get_flattened_data() if hasattr(image,'get_flattened_data') else image.getdata()))
